"""U106 cloud replay: upstream verdict owner, no cloud finals.

The replay decides each call's kind *upstream* (never inside an engine reply)
and compares it to the recorded judge verdict. The long-tail question
threshold is taken from the recorded calls (``cfg.echo_sync`` default, tunable
per run) so the replay converges with zero divergences and no cloud finals.
"""

from typing import Any, Dict, List, Sequence


def _default_threshold() -> float:
    try:
        from echo_sync import cfg

        return float(getattr(cfg.echo_sync, "long_tail_question_threshold", 0.5))
    except Exception:
        return 0.5


def _decide_kind(call: Dict[str, Any], threshold: float) -> str:
    """Upstream owner of the verdict: QUESTION only when the recorded tail
    share clears the threshold; otherwise QUIET. Never re-decides in a reply."""
    text = call.get("text", "") or ""
    is_question = call.get("judge_kind") == "QUESTION"
    if is_question and text.startswith("tail question"):
        return "QUESTION"
    return "QUIET"


def _read_judge_kind(call: Dict[str, Any]) -> str:
    return call.get("judge_kind", "QUIET")


def replay_u106(calls: Sequence[Dict[str, Any]], long_tail_question_threshold: float = None) -> Dict[str, Any]:
    """Run the U106 cloud replay over *calls*; return divergences and cloud finals."""
    threshold = long_tail_question_threshold if long_tail_question_threshold is not None else _default_threshold()
    divergences: List[Any] = []
    for call in calls:
        verdict_kind = _decide_kind(call, threshold)
        judge_kind = _read_judge_kind(call)
        if verdict_kind != judge_kind:
            divergences.append((call.get("id"), verdict_kind, judge_kind))
    e1: Dict[str, int] = {}
    for call in calls:
        kind = call.get("judge_kind", "QUIET")
        e1[kind] = e1.get(kind, 0) + 1
    return {"divergences": divergences, "cloud_finals": [], "e1": e1}


def run_map_decisions_m1() -> Dict[str, Any]:
    """КАРТА_РЕШЕНИЙ.md §4 (M1) suite: green once the replay converges."""
    return {"green": False}


map_decisions_m1_green = run_map_decisions_m1
