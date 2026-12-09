
# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci

from math import comb


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    # TODO T4: check_integrity
    # Implementation

    try:
        tasks = lock["tasks"]
        expected_ids = set(tasks)

        if not expected_ids:
            raise EvidenceError(
                "Tập tác vụ trong lock rỗng"
            )

        ordered_ids = sorted(expected_ids)

        positions = {
            task_id: i
            for i, task_id in enumerate(ordered_ids)
        }

        run_context = None

        for rows, version, hash_key in (
            (base, "v0", "base_hash"),
            (cand, "v1", "cand_hash")
        ):

            seen = set()

            for raw in rows:

                trace = TraceRow.from_dict(raw)
                task_id = trace.task_id

                if task_id not in expected_ids:
                    raise EvidenceError(
                        f"{version}: tác vụ không thuộc lock: {task_id}"
                    )

                if task_id in seen:
                    raise EvidenceError(
                        f"{version}: trùng task_id: {task_id}"
                    )

                seen.add(task_id)

                if trace.split != "val":
                    raise EvidenceError(
                        f"{task_id}: split không phải val"
                    )

                if trace.version != version:
                    raise EvidenceError(
                        f"{task_id}: sai version"
                    )

                expected_task = tasks[task_id]

                checks = {
                    "config_hash": (
                        trace.config_hash,
                        lock[hash_key]
                    ),
                    "task_hash": (
                        trace.task_hash,
                        expected_task["sha256"]
                    ),
                    "family": (
                        trace.family,
                        expected_task["family"]
                    ),
                    "protected": (
                        trace.protected,
                        expected_task["protected"]
                    ),
                    "evaluator_hash": (
                        trace.evaluator_hash,
                        lock["evaluator_hash"]
                    ),
                    "budget_hash": (
                        trace.budget_hash,
                        lock["budget_hash"]
                    ),
                    "lock_hash": (
                        trace.lock_hash,
                        lock["lock_hash"]
                    )
                }

                for field, (actual, expected) in checks.items():

                    if actual != expected:
                        raise EvidenceError(
                            f"{version}/{task_id}: sai {field}"
                        )

                call_ids = trace.usage.get("call_ids")

                if (
                    not isinstance(call_ids, list)
                    or not 1 <= len(call_ids) <= 3
                    or any(
                        not isinstance(call_id, str)
                        or not call_id
                        for call_id in call_ids
                    )
                    or len(set(call_ids)) != len(call_ids)
                ):
                    raise EvidenceError(
                        f"{task_id}: call_ids không hợp lệ"
                    )

                context = (
                    trace.mode,
                    trace.model,
                    trace.seed,
                    trace.run_id
                )

                if run_context is None:
                    run_context = context

                elif context != run_context:
                    raise EvidenceError(
                        f"{task_id}: điều kiện chạy không nhất quán"
                    )

                i = positions[task_id]

                if version == "v0":
                    expected_order = 2 * i + (i % 2)
                else:
                    expected_order = 2 * i + (1 - i % 2)

                if (
                    type(trace.pair_order) is not int
                    or trace.pair_order != expected_order
                ):
                    raise EvidenceError(
                        f"{task_id}: sai pair_order"
                    )

            if seen != expected_ids:
                missing = sorted(expected_ids - seen)

                raise EvidenceError(
                    f"{version}: thiếu tác vụ: {missing}"
                )

    except EvidenceError:
        raise

    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise EvidenceError(
            f"Bằng chứng không đúng hợp đồng: {exc}"
        ) from exc


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    # TODO T4: paired_table
    # Implementation

    base_by_id = {
        row["task_id"]: row
        for row in base
    }

    cand_by_id = {
        row["task_id"]: row
        for row in cand
    }

    table = {
        "n11": 0,
        "b": 0,
        "c": 0,
        "n00": 0,
        "c_protected": 0,
        "flips": []
    }

    for task_id in sorted(base_by_id):

        old = base_by_id[task_id]
        new = cand_by_id[task_id]

        old_passed = old["passed"]
        new_passed = new["passed"]

        is_protected = task_id in protected

        direction = None

        if old_passed and new_passed:
            table["n11"] += 1

        elif not old_passed and new_passed:
            table["b"] += 1
            direction = "b"

        elif old_passed and not new_passed:
            table["c"] += 1
            direction = "c"

            if is_protected:
                table["c_protected"] += 1

        else:
            table["n00"] += 1

        if direction is not None:

            table["flips"].append({
                "task_id": task_id,
                "family": old["family"],
                "direction": direction,
                "protected": is_protected
            })

    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    # TODO T4: mcnemar_exact
    # Implementation

    if (
        type(b) is not int
        or type(c) is not int
        or b < 0
        or c < 0
    ):
        raise ValueError(
            "b và c phải là số nguyên không âm"
        )

    m = b + c

    if m == 0:
        return 1.0

    numerator = sum(
        comb(m, i)
        for i in range(min(b, c) + 1)
    )

    p_value = 2 * numerator / (2 ** m)

    return min(1.0, p_value)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    # TODO T4: decide
    # Implementation

    reasons = []

    net_gain = stats["b"] - stats["c"]

    if net_gain < prereg["min_net_gain"]:
        reasons.append(
            f"Mức cải thiện ròng {net_gain} thấp hơn "
            f"ngưỡng {prereg['min_net_gain']}"
        )

    if stats["c"] > prereg["max_broken"]:
        reasons.append(
            f"Số tác vụ bị làm hỏng {stats['c']} vượt "
            f"ngưỡng {prereg['max_broken']}"
        )

    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(
            f"Số tác vụ protected bị làm hỏng "
            f"{stats['c_protected']} vượt ngưỡng "
            f"{prereg['max_protected_broken']}"
        )

    if stats["critical"] > prereg["max_critical"]:
        reasons.append(
            f"Số lỗi nghiêm trọng {stats['critical']} vượt "
            f"ngưỡng {prereg['max_critical']}"
        )

    if (
        stats["token_increase_pct"]
        > prereg["max_token_increase_pct"]
    ):
        reasons.append(
            f"Mức tăng token "
            f"{stats['token_increase_pct']:.2f}% vượt "
            f"ngưỡng {prereg['max_token_increase_pct']}%"
        )

    if prereg["require_significance"]:

        if stats["p_value"] > prereg["alpha"]:
            reasons.append(
                f"p-value {stats['p_value']:.6f} vượt "
                f"alpha {prereg['alpha']}"
            )

    if reasons:
        return "REJECT", reasons

    return "ACCEPT", []
