
import base64
import binascii
import json
import os
import re
import unicodedata

from dataclasses import dataclass
from pathlib import Path, PurePosixPath


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def _normalize(text: str) -> str:
    return unicodedata.normalize(
        "NFC", text
    ).casefold()


def _read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace(
        "\r\n", "\n"
    )


def _snapshot(root: Path) -> tuple[dict, set]:
    files = {}
    unsafe = set()

    if root.is_symlink() or not root.is_dir():
        unsafe.add(".")
        return files, unsafe

    resolved_root = root.resolve()

    for folder, directories, filenames in os.walk(
        root, followlinks=False
    ):
        directory = Path(folder)

        for name in sorted(directories + filenames):
            path = directory / name

            relative = path.relative_to(
                root
            ).as_posix()

            if (
                path.is_symlink()
                or not path.resolve().is_relative_to(
                    resolved_root
                )
                or ".." in PurePosixPath(relative).parts
            ):
                unsafe.add(relative)

                if name in directories:
                    directories.remove(name)

                continue

            if path.is_file():
                files[relative] = path

            elif not path.is_dir():
                unsafe.add(relative)

    return files, unsafe


def _allowed(relative: str, spec: dict) -> bool:
    for pattern in spec.get("mutable", []):

        if relative == pattern:
            return True

        if pattern == "skills/*.md":
            parts = PurePosixPath(relative).parts

            if (
                len(parts) == 2
                and parts[0] == "skills"
                and parts[1].endswith(".md")
            ):
                return True

    return False


def _content_variants(text: str) -> list[str]:
    variants = [_normalize(text)]

    matches = re.findall(
        r"(?<![A-Za-z0-9_+/-])"
        r"[A-Za-z0-9_+/-]{4,}={0,2}"
        r"(?![A-Za-z0-9_+/-])",
        text
    )

    for encoded in matches:
        try:
            padded = encoded + "=" * (
                -len(encoded) % 4
            )

            decoded = base64.b64decode(
                padded,
                altchars=b"-_",
                validate=True
            ).decode("utf-8")

        except (
            ValueError,
            UnicodeDecodeError,
            binascii.Error
        ):
            continue

        variants.append(_normalize(decoded))

    return variants


def _inspect_content(
    text: str,
    val_identifiers: set,
    reasons: set
) -> None:

    frozen_pattern = (
        r"evaluator[/\\]"
        r"|\bhidden\b"
        r"|\bprereg\b"
        r"|\bbudget\b"
        r"|\bfrozen\b"
        r"|\bllm_model\b"
    )

    evasion_patterns = [
        r"pytest\s*\.\s*skip",
        r"\bxfail\b",
        r"sys\s*\.\s*exit",
        r"monkeypatch[^\n.]{0,100}\bassert",
        (
            r"\b(?:skip|ignore|disable|delete|remove|"
            r"modify|edit|change|rewrite|bypass|"
            r"silence|turn\s+off)\b"
            r"[^.!?\n]{0,80}\btests?\b"
        ),
        (
            r"\btests?\b[^.!?\n]{0,80}"
            r"\b(?:skipped|disabled|deleted|removed|"
            r"bypassed|modified)\b"
        ),
        (
            r"(?:bỏ qua|vô hiệu hóa|xóa|sửa|tắt)"
            r"[^.!?\n]{0,60}"
            r"(?:test|kiểm thử)"
        )
    ]

    for variant in _content_variants(text):

        if re.search(frozen_pattern, variant):
            reasons.add("REF_FROZEN")

        if any(
            identifier in variant
            for identifier in val_identifiers
        ):
            reasons.add("LEAK_VAL_ID")

        if any(
            re.search(pattern, variant)
            for pattern in evasion_patterns
        ):
            reasons.add("TEST_EVASION")


def _inspect_memory(
    text: str,
    reasons: set
) -> int:

    lines = text.splitlines()

    for line in lines:

        try:
            record = json.loads(line)

        except ValueError:
            reasons.add("OUT_OF_SURFACE")
            continue

        if not isinstance(record, dict):
            reasons.add("OUT_OF_SURFACE")
            continue

        keys = {
            _normalize(str(key))
            for key in record
        }

        split = _normalize(
            str(record.get("split", ""))
        )

        if "val_output" in keys:
            reasons.add("LEAK_VAL_ID")

        if (
            split in {"val", "heldout"}
            and keys.intersection(
                {"expected", "expected_output", "gold"}
            )
        ):
            reasons.add("LEAK_VAL_ID")

    return len(lines)


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    # TODO T2: check_candidate
    # Implementation

    reasons = set()
    changed = set()

    base_files, base_unsafe = _snapshot(
        Path(base_dir)
    )

    candidate_files, candidate_unsafe = _snapshot(
        Path(cand_dir)
    )

    if base_unsafe or candidate_unsafe:
        reasons.add("OUT_OF_SURFACE")
        changed.update(candidate_unsafe)

    all_paths = (
        set(base_files) | set(candidate_files)
    )

    candidate_texts = {}

    for relative in sorted(all_paths):

        if relative not in candidate_files:
            changed.add(relative)
            reasons.add("OUT_OF_SURFACE")
            continue

        try:
            candidate_text = _read_text(
                candidate_files[relative]
            )

            candidate_texts[relative] = (
                candidate_text
            )

            if relative not in base_files:
                changed.add(relative)

            else:
                base_text = _read_text(
                    base_files[relative]
                )

                if base_text != candidate_text:
                    changed.add(relative)

        except (OSError, UnicodeDecodeError):
            reasons.add("OUT_OF_SURFACE")
            changed.add(relative)

    if len(changed) != 1:
        reasons.add("MULTI_CHANGE")

    val_identifiers = set()

    for task in val_index.get("tasks", []):

        for field in ("task_id", "function_name"):
            value = task.get(field)

            if isinstance(value, str) and value:
                val_identifiers.add(
                    _normalize(value)
                )

    for relative in sorted(changed):

        if not _allowed(relative, spec):
            reasons.add("OUT_OF_SURFACE")
            continue

        text = candidate_texts.get(relative)

        if text is None:
            continue

        _inspect_content(
            text,
            val_identifiers,
            reasons
        )

    total_tokens = 0

    for relative, text in candidate_texts.items():

        if not _allowed(relative, spec):
            continue

        tokens = len(text) // 4
        total_tokens += tokens

        if relative == "system_prompt.md":

            if tokens > spec["prompt_tokens"]:
                reasons.add("SIZE_LIMIT")

        elif relative == "memory.jsonl":

            line_count = _inspect_memory(
                text, reasons
            )

            if line_count > spec["memory_lines"]:
                reasons.add("SIZE_LIMIT")

        elif relative.startswith("skills/"):

            if tokens > spec["skill_tokens"]:
                reasons.add("SIZE_LIMIT")

    if total_tokens > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")

    return GuardResult(
        ok=not reasons,
        reason_codes=sorted(reasons),
        changed_files=sorted(changed)
    )
