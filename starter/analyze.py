
import json
from pathlib import Path
from dataclasses import dataclass


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    # TODO T1: load_dev_trace
    # Implementation

    rows = []

    with Path(path).open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            row = json.loads(line)

            if not isinstance(row, dict):
                raise ValueError(
                    f"Invalid JSON object at line {line_number}"
                )

            if row.get("split") != "dev":
                raise SplitError(
                    f"Expected dev split at line {line_number}"
                )

            rows.append(row)

    return rows


def cluster_failures(
    rows: list[dict],
    min_size: int = 3
) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    # TODO T1: cluster_failures
    # Implementation

    if min_size < 1:
        raise ValueError("min_size must be at least 1")

    groups = {}

    for row in rows:

        if row.get("split") != "dev":
            raise SplitError("Only dev traces are allowed")

        if row.get("passed") is not False:
            continue

        tags = row.get("failed_tags", [])

        if not tags:
            continue

        task_id = row["task_id"]
        family = row["family"]
        key = f"{family}:{tags[0]}"

        if key not in groups:
            groups[key] = {
                "task_ids": set(),
                "evidence": []
            }

        group = groups[key]
        group["task_ids"].add(task_id)

        for event in row.get("events", []):

            if event.get("type") != "test_result":
                continue

            evidence = {
                "task_id": task_id,
                "split": "dev",
                "event": event
            }

            if evidence not in group["evidence"]:
                group["evidence"].append(evidence)

    clusters = []

    for key in sorted(groups):

        group = groups[key]

        if len(group["task_ids"]) < min_size:
            continue

        if len(group["evidence"]) < 2:
            continue

        evidence = sorted(
            group["evidence"],
            key=lambda item: (
                item["task_id"],
                json.dumps(
                    item["event"],
                    sort_keys=True,
                    ensure_ascii=False
                )
            )
        )

        clusters.append(
            Cluster(
                key=key,
                task_ids=sorted(group["task_ids"]),
                evidence=evidence,
                hypothesis="",
                split="dev"
            )
        )

    return clusters
