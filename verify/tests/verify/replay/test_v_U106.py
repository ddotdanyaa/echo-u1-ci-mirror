"""U106: измерительный инструмент S8-A — реплей звонка с облаком."""
from echo_sync.u106_replay import replay_u106, run_map_decisions_m1

def test_replay_u106_carries_e1_counters():
    """Инструмент должен возвращать счётчики E1 (поле e1)."""
    calls = [{'id': 'q1', 'text': 'tail question 1', 'judge_kind': 'QUESTION'}]
    result = replay_u106(calls)
    assert isinstance(result, dict)
    assert 'e1' in result, f"replay_u106 не возвращает счётчики E1 (поле e1): {result}"

def test_replay_u106_not_false_green_when_no_finals():
    """run_map_decisions_m1 не должен быть безусловно зелёным."""
    green_result = run_map_decisions_m1()
    assert isinstance(green_result, dict)
    # Сейчас это возвращает {"green": True}, что является "ложным успехом"
    assert green_result.get('green') is not True, "run_map_decisions_m1 — ложный успех (green=True)"
