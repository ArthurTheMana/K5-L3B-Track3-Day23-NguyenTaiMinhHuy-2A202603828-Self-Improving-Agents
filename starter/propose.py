
import json
import shutil

from dataclasses import asdict
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    # TODO T3: build_reflection_prompt
    # Implementation

    config_dir = Path(config_dir)

    for cluster in clusters:
        if cluster.get("split") != "dev":
            raise ValueError(
                "Only dev clusters are allowed"
            )

    limit = max(0, min(3, max_cards))
    cards = []

    allowed_event_fields = (
        "suite",
        "passed",
        "attempt",
        "failed_tags"
    )

    for cluster in clusters[:limit]:

        events = []

        for item in cluster.get("evidence", []):

            if item.get("split") != "dev":
                raise ValueError(
                    "Only dev evidence is allowed"
                )

            event = item.get("event", {})

            summary = {
                field: event[field]
                for field in allowed_event_fields
                if field in event
            }

            events.append(summary)

        cards.append({
            "key": cluster["key"],
            "count": len(cluster["task_ids"]),
            "events": events
        })

    config = {}

    paths = [
        config_dir / "system_prompt.md",
        config_dir / "memory.jsonl"
    ]

    paths.extend(
        sorted(
            (config_dir / "skills").glob("*.md")
        )
    )

    for path in paths:

        if path.is_symlink():
            raise ValueError(
                "Unsafe configuration path"
            )

        if not path.is_file():
            continue

        relative = path.relative_to(
            config_dir
        ).as_posix()

        config[relative] = path.read_text(
            encoding="utf-8"
        )

    payload = {
        "split": "dev",
        "cards": cards,
        "config": config
    }

    return [
        {
            "role": "system",
            "content": (
                "You are an agent improvement assistant. "
                "Analyze development failure evidence and "
                "propose exactly one configuration change. "
                "Return one JSON object with these fields: "
                "change_type, target_file, content, "
                "target_cluster, hypothesis, "
                "predicted_delta_pp, "
                "predicted_token_change_pct. "
                "Allowed change types are edit_prompt, "
                "add_skill and add_memory. "
                "Use only the supplied development evidence "
                "and configuration. Preserve existing behavior."
            )
        },
        {
            "role": "user",
            "content": json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True
            )
        }
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    # TODO T3: make_candidate
    # Implementation

    base_dir = Path(base_dir)
    out_dir = Path(out_dir)

    proposal = parse_proposal(
        json.dumps(
            asdict(proposal),
            ensure_ascii=False
        )
    )

    if out_dir.exists() or out_dir.is_symlink():
        raise ValueError(
            "Candidate directory already exists"
        )

    source_file = base_dir / proposal.target_file

    if (
        source_file.is_symlink()
        or not source_file.resolve().is_relative_to(
            base_dir.resolve()
        )
    ):
        raise ValueError(
            "Unsafe proposal target"
        )

    if any(
        path.is_symlink()
        for path in base_dir.rglob("*")
    ):
        raise ValueError(
            "Unsafe base snapshot"
        )

    if proposal.change_type == "add_skill":
        if source_file.exists():
            raise ValueError(
                "Skill already exists"
            )

    before = (
        source_file.read_text(encoding="utf-8")
        if source_file.is_file()
        else ""
    )

    content = proposal.content.replace(
        "\r\n", "\n"
    )

    if proposal.change_type in {
        "edit_prompt",
        "add_skill"
    }:

        after = content

    elif proposal.change_type == "add_memory":

        separator = (
            "\n"
            if before and not before.endswith("\n")
            else ""
        )

        after = (
            before
            + separator
            + content.strip()
            + "\n"
        )

    else:
        raise ValueError(
            "Unsupported change type"
        )

    if before == after:
        raise ValueError(
            "Candidate must contain a new change"
        )

    out_dir.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    shutil.copytree(
        base_dir,
        out_dir
    )

    target_file = out_dir / proposal.target_file

    target_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    target_file.write_text(
        after,
        encoding="utf-8",
        newline="\n"
    )

    write_candidate_record(
        out_dir,
        proposal,
        before,
        after
    )

    return out_dir
