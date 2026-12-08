"""fac-166: один контроллер инвариантов потока — на каждой стадии (подача→очередь→исполнитель→ворота→Trunk→verify-rows/replay14→закрытие строки) вход n за время t даёт выход m; застрявшее фиксирует узел разрыва и само отправляет его в ремонт тем же конвейером; все события привязаны к ID строки и SHA.

Приёмка: «—» (из формулировки): в реальном звонке вопрос, который база не решает сама, доходит до job (исполнитель), и если job не отвечает (застрял на стадии «исполнитель»), поток обязан зафиксировать узел разрыва («исполнитель») с ID строки (fac-166) и SHA — row_status.read('fac-166') не «блокер», а запись о разрыве. Красный: ничего не записывает узел разрыва в row_status — read возвращает «блокер», assert падает.
"""
import time
from pathlib import Path

import pytest

from echo_sync import row_status
from route_kit import call                       # noqa: F401 - call is the fixture

ROW_ID = 'fac-166'
SHA = '980c85a0015da78c'


def test_a_question_the_base_cannot_answer_reaches_the_executor_on_the_real_call(call):
    """Приёмка: «подача→очередь→исполнитель» — на настоящем ControlledMedia вопрос, который база не решает сама
    (не quick_math), доходит до стадии «исполнитель»: rig.fake.runs растёт (job запрошен)."""
    rig = call(fast_text='on')
    import helpers_s6_state as S
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', 'Что ты думаешь о погоде сегодня?'))
    rig.pump(0.5)
    assert rig.fake.runs, f'the question did not reach the executor: no job was asked ({len(rig.fake.runs)} runs)'


def test_when_the_executor_is_stuck_the_flow_records_the_break_node_with_the_row_id(call):
    """Приёмка: «застрявшее фиксирует узел разрыва» — когда исполнитель застрял (job запрошен, но ответа нет),
    поток обязан зафиксировать узел разрыва («исполнитель») с ID строки fac-166: row_status.read('fac-166') не «блокер»,
    а запись о разрыве. Красный: ничего не записывает узел разрыва — read возвращает «блокер», assert падает."""
    rig = call(fast_text='on')
    import helpers_s6_state as S
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', 'Что ты думаешь о погоде сегодня?'))
    rig.pump(0.5)
    assert rig.fake.runs, 'precondition: the job was asked (the question reached the executor)'
    # the executor is stuck: we do NOT answer the job, we only advance time past the give-up window
    rig.pump(12.0)
    # the flow invariant controller must have recorded the break at the executor stage for this row
    state = row_status.read(ROW_ID)
    assert state != 'блокер', (
        f'the flow break at the executor stage was not recorded for {ROW_ID}: row_status still returns the default «блокер»'
    )
    assert 'executor' in str(state).lower() or 'исполнитель' in str(state).lower() or 'break' in str(state).lower(), (
        f'the recorded state {state!r} does not name the break node (executor)'
    )


def test_flow_break_events_are_tied_to_the_row_id_and_the_sha(call):
    """Приёмка: «все события привязаны к ID строки и SHA» — запись о разрыве потока несёт ID строки (fac-166) и SHA
    текущего коммита. Красный: row_status не записывает ни ID, ни SHA — assert на наличие SHA в записи падает."""
    import subprocess
    root = Path(__file__).resolve().parents[3]
    sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True).stdout.strip()[:16]
    rig = call(fast_text='on')
    import helpers_s6_state as S
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', 'Что ты думаешь о погоде сегодня?'))
    rig.pump(0.5)
    assert rig.fake.runs, 'precondition: the job was asked'
    rig.pump(12.0)
    state = row_status.read(ROW_ID)
    assert state != 'блокер', f'row_status for {ROW_ID} is still the default «блокер» — no break was recorded'
    assert sha in str(state) or SHA in str(state), (
        f'the break record {state!r} does not tie the event to the row SHA ({sha})'
    )
