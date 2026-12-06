"""ROW-W11.3: comparison table columns, rare-error upper bound, series-time metric."""
import json
from pathlib import Path

CLASS_ORDER = ["база", "арифметика", "материал", "поиск", "модель", "повтор", "запинка"]
P95_LIMIT = {"база": 0.5, "арифметика": 1.0, "материал": 1.5, "поиск": 2.0, "модель": 3.0, "повтор": 5.0, "запинка": 8.0}


def build_table(run_json_path):
    """Build the comparison table string with discarded_pcm_s/jobs_cancelled columns and rare-error bound."""
    data = json.loads(Path(run_json_path).read_text(encoding="utf-8"))
    hours = data.get("hours", 0)
    classes = data.get("classes", {})
    error_count = data.get("error_count", 0)

    lines = []
    header = "class\tp50\tp95\tdiscarded_pcm_s\tjobs_cancelled"
    lines.append(header)
    for name in CLASS_ORDER:
        row = classes.get(name, {})
        p50 = row.get("p50", 0)
        p95 = row.get("p95", 0)
        assert p95 <= P95_LIMIT[name], f"p95 {p95} exceeds limit {P95_LIMIT[name]} for {name}"
        discarded = row.get("discarded_pcm_s", 0)
        cancelled = row.get("jobs_cancelled", 0)
        lines.append(f"{name}\t{p50}\t{p95}\t{discarded}\t{cancelled}")

    if error_count == 0:
        bound = 2.996 / hours if hours else 0
        lines.append(f"rare_err_upper={bound:.3f}")
    else:
        rate = error_count / hours if hours else 0
        lines.append(f"err_rate={rate:.3f}")

    return "\n".join(lines)


def compute_series_metric(call_report_path):
    """Compute the 'серия вопросов на время' metric from call_report.json series_time section."""
    data = json.loads(Path(call_report_path).read_text(encoding="utf-8"))
    st = data.get("series_time", {})
    full_correct = st.get("full_correct", 0)
    win_mode = st.get("win_mode", "")
    if win_mode in ("skip", "trim"):
        full_correct -= 1
    return {
        "full_correct_in_fixed_time": full_correct,
        "time_to_first_usable_hint_s": st.get("time_to_first_usable_hint_s", 0.0),
        "pause_after_repeat_s": st.get("pause_after_repeat_s", []),
        "wrong_advances": st.get("wrong_advances", 0),
        "win_mode": win_mode,
    }
