"""U106: измерительный инструмент S8-A — реплей звонка с облаком.

Строка бэклога: BACKLOG_ECHO.md:1763. ID: U106.

Приёмка («Готово, когда»): «cloud_replay.py нет; echo_sync/u106_replay.py — ложный успех
(green всегда True); счётчиков E1 нет — … проверить, что инструмент реплея на claude/one».

Тест проверяет ПОВЕДЕНИЕ из приёмки через существующий модуль echo_sync.u106_replay
(разрешённый путь echo_sync/):

1) replay_u106 возвращает счётчики E1 (поле ``e1``) — строка требует «счётчиков E1», а их нет;
2) инструмент не является ложным успехом: ``run_map_decisions_m1`` не должен возвращать
   ``green=True`` безусловно, когда в повторе есть расхождения (divergences) или нет финалов облака.

Красный: ``replay_u106`` не возвращает ``e1`` (AssertionError), а ``run_map_decisions_m1``
возвращает ``{"green": True}`` всегда — оба assert'а падают на поведение, не на импорт."""
from typing import Any, Dict, List


def _load_module():
    # модуль в разрешённом пути echo_sync/
    from echo_sync.u106_replay import replay_u106, run_map_decisions_m1
    return replay_u106, run_map_decisions_m1


def test_replay_u106_carries_e1_counters():
    """'готово, когда': у инструмента реплея есть счётчики E1 (поле e1 в результате).
    Строка требует «счётчиков E1», а их нет. Красный: replay_u106 не возвращает e1."""
    replay_u106, _ = _load_module()
    calls = [
        {'id': 'q1', 'text': 'tail question 1', 'judge_kind': 'QUESTION'},
        {'id': 'q2', 'text': 'что с амортизацией', 'judge_kind': 'QUIET'},
    ]
    result = replay_u106(calls)
    assert isinstance(result, dict), f'replay_u106 вернул {type(result).__name__}, а должен dict'
    assert 'e1' in result, (
        f'инструмент replay_u106 не возвращает счётчики E1 (поле e1): {result}'
    )


def test_replay_u106_not_false_green_when_divergences():
    """'готово, когда': инструмент не ложный успех — run_map_decisions_m1 не должен быть
    безусловно зелёным, когда повтор даёт расхождения. Красный: сейчас он всегда {"green": True}."""
    _, run_map_decisions_m1 = _load_module()
    green = run_map_decisions_m1()
    assert isinstance(green, dict), (
        f'run_map_decisions_m1 вернул {type(green).__name__}, а должен dict'
    )
    # если инструмент безусловно зелёный — это ложный успех, приёмка требует его замены
    assert green.get('green') is not True, (
        f'run_map_decisions_m1 — ложный успех: возвращает green=True безусловно: {green}'
    )
