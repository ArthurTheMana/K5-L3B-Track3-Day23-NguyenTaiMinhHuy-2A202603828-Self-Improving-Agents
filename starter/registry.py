
import shutil
import tempfile

from pathlib import Path

# Giữ nguyên tên smoke ở mức module: test thay hàm này bằng bản giả.
# Cho sẵn thêm: harness.registry_ops.snapshot(registry_dir, version) kiểm schema
# state, checksum memory và manifest <version>.sha256.json; harness.contracts có
# file_hash, tree_hash, write_json, atomic_text; tools.lock có verify.
from harness.registry_ops import (
    ReleaseBlocked,
    smoke,
    smoke_label,
    snapshot,
)

from harness.contracts import (
    file_hash,
    tree_hash,
    read_json,
    write_json,
    atomic_text,
)

from tools import lock as candidate_lock


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    """Nhận phiên bản v1, đường dẫn biên bản gate, lock và phê duyệt tường minh.

    lock là <workspace>/results/lock.json, vì vậy workspace = lock.parent.parent
    và registry = workspace/"versions". Trình tự:

    1. Chặn khi approve khác True hoặc version khác "v1".
    2. tools.lock.verify(workspace, lock) xác minh ứng viên và PREREG còn khớp.
    3. Biên bản gate phải ACCEPT, exit_code 0, lock_hash bằng file_hash(lock),
       cand_hash và prereg_hash khớp lock.
    4. Chép candidates/<tên trong lock> sang thư mục tạm, ghi lại
       state.json.memory_sha256 = file_hash(memory.jsonl).
    5. smoke(thư mục tạm, workspace) trả {"passed": 3, "total": 3} mới đi tiếp.
    6. Tạo versions/v1 (đã có mà tree_hash khác thì chặn), ghi
       versions/v1.sha256.json = {"snapshot_hash": ...}, rồi atomic_text ACTIVE.

    Trả {"active": "v1", "smoke": "3/3", "snapshot_hash": ...}; smoke là chuỗi
    do smoke_label tạo. Mọi điều kiện không đạt ném ReleaseBlocked và giữ
    ACTIVE. Ví dụ smoke 2/3 chặn phát hành v1.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    # TODO T5: release
    # Implementation

    if approve is not True:
        raise ReleaseBlocked(
            "Cần phê duyệt tường minh trước khi release"
        )

    if version != "v1":
        raise ReleaseBlocked(
            "Chỉ cho phép release phiên bản v1"
        )

    lock = Path(lock).resolve()
    gate_report = Path(gate_report).resolve()

    workspace = lock.parent.parent
    registry_dir = workspace / "versions"

    try:
        locked = candidate_lock.verify(
            workspace,
            lock
        )

        report = read_json(gate_report)

        if (
            report.get("decision") != "ACCEPT"
            or report.get("exit_code") != 0
        ):
            raise ReleaseBlocked(
                "Gate chưa chấp nhận ứng viên"
            )

        expected = {
            "lock_hash": file_hash(lock),
            "cand_hash": locked["cand_hash"],
            "prereg_hash": locked["prereg_hash"],
        }

        for field, value in expected.items():

            if report.get(field) != value:
                raise ReleaseBlocked(
                    f"Gate report không khớp {field}"
                )

        candidate_name = locked["candidate"]

        source = (
            workspace
            / "candidates"
            / candidate_name
        )

        if (
            not source.is_dir()
            or source.is_symlink()
            or not source.resolve().is_relative_to(
                (workspace / "candidates").resolve()
            )
        ):
            raise ReleaseBlocked(
                "Candidate snapshot không hợp lệ"
            )

        with tempfile.TemporaryDirectory(
            prefix="release-",
            dir=registry_dir
        ) as temporary:

            staged = Path(temporary) / "v1"

            shutil.copytree(source, staged)

            state_path = staged / "state.json"
            memory_path = staged / "memory.jsonl"

            state = read_json(state_path)

            state["memory_sha256"] = file_hash(
                memory_path
            )

            write_json(state_path, state)

            smoke_result = smoke(
                staged,
                workspace
            )

            if smoke_result != {
                "passed": 3,
                "total": 3
            }:
                raise ReleaseBlocked(
                    "Smoke tests không đạt 3/3"
                )

            snapshot_hash = tree_hash(staged)

            destination = registry_dir / version

            if destination.is_symlink():
                raise ReleaseBlocked(
                    "Snapshot đích không hợp lệ"
                )

            if destination.exists():

                if (
                    not destination.is_dir()
                    or tree_hash(destination)
                    != snapshot_hash
                ):
                    raise ReleaseBlocked(
                        "Snapshot v1 hiện có không khớp"
                    )

            else:
                staged.rename(destination)

            manifest = (
                registry_dir
                / f"{version}.sha256.json"
            )

            write_json(
                manifest,
                {"snapshot_hash": snapshot_hash}
            )

            # Verify the snapshot before changing ACTIVE.
            snapshot(registry_dir, version)

            atomic_text(
                registry_dir / "ACTIVE",
                version + "\n"
            )

        return {
            "active": version,
            "smoke": smoke_label(smoke_result),
            "snapshot_hash": snapshot_hash
        }

    except ReleaseBlocked:
        raise

    except Exception as exc:
        raise ReleaseBlocked(
            f"Release thất bại: {exc}"
        ) from exc


def rollback(to: str, registry_dir: Path) -> dict:
    """Nhận phiên bản đích và thư mục registry, trả biên bản khôi phục.

    snapshot(registry_dir, to) kiểm snapshot và state trước, sau đó
    smoke(đường dẫn snapshot) phải đạt, cuối cùng mới đổi ACTIVE nguyên tử bằng
    atomic_text. registry_dir có thể là bản nháp ngoài versions/, smoke mặc
    định lấy tác vụ từ workspace của lab. Trả active, smoke (chuỗi "3/3"),
    state_restored, state_sha256 (file_hash của state.json), memory_sha256
    (giá trị trong state). Nếu ACTIVE đã đúng đích, không ghi lại con trỏ và
    trả cùng biên bản. Snapshot thiếu, lỗi schema hoặc smoke trượt gây
    ReleaseBlocked. Ví dụ v1 về v0 cho active="v0", state_restored=True.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    # TODO T5: rollback
    # Implementation

    registry_dir = Path(registry_dir)

    try:
        target, state = snapshot(
            registry_dir,
            to
        )

        smoke_result = smoke(target)

        if smoke_result != {
            "passed": 3,
            "total": 3
        }:
            raise ReleaseBlocked(
                "Rollback smoke tests không đạt 3/3"
            )

        state_sha256 = file_hash(
            target / "state.json"
        )

        memory_sha256 = state["memory_sha256"]

        active_path = registry_dir / "ACTIVE"

        current = active_path.read_text(
            encoding="utf-8"
        ).strip()

        # Idempotency: avoid rewriting ACTIVE
        # when the requested version is already active.
        if current != to:

            atomic_text(
                active_path,
                to + "\n"
            )

        return {
            "active": to,
            "smoke": smoke_label(smoke_result),
            "state_restored": True,
            "state_sha256": state_sha256,
            "memory_sha256": memory_sha256
        }

    except ReleaseBlocked:
        raise

    except Exception as exc:
        raise ReleaseBlocked(
            f"Rollback thất bại: {exc}"
        ) from exc
