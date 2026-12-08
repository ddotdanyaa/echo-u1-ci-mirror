"""fac-138: самопочинка станка — 6 классов сбоев, лестница ремонта, учения (план 00.18).

Строка: «Самопочинка станка: 6 классов сбоев, лестница ремонта, учения (план 00.18)».
Приёмка: «учения на игрушечном проекте: каждый из 6 классов чинится сам без человека; ссылки на прогоны».

Тест гонит НАСТОЯЩИЙ ControlledMedia через ``tools.replay.chaos.run`` (the stand wires the real ``ControlledMedia``,
``NativeMediaSocket``, ``ShadowEar`` and ``FastText``; the clock is the world's). For each of the 6 failure classes the
drill runs a 5-question chain with the fault injected at step 2. Self-healing means: after the fault the chain finishes
with no HARD violation — every later question gets its own answer, the call stays alive, no old answer comes back, no
portion is stuck, the log names the cause. The "links to the runs" are the questions the drill asked (``out.asked``) —
the drill must record what it ran — and a ``run_link`` on the outcome that names the run. Not run on the laptop. A red
test is a defect card for the repair ladder.
"""
import os
import sys
from pathlib import Path

import pytest

from scenario_kit import LIVE_RULES, TICK, call      # noqa: F401 - call is the fixture of the directory

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.replay import chaos                        # noqa: E402

# the 6 failure classes the repair ladder must cover: the model stops answering, the model breaks mid-answer,
# the ear dies, the phone line drops, the live helper dies, the synthesis fails.
FAULTS6 = ('model_hang', 'model_cut', 'ear_down', 'ws_drop', 'helper_dead', 'no_audio')


def _run_drill(fault):
    """One drill on the toy project: a 5-question chain, the fault at the 2nd question. Returns the outcome the stand recorded."""
    return chaos.run(0, fault, at=2)


def test_each_of_the_6_failure_classes_self_heals_without_a_human():
    """Acceptance: «каждый из 6 классов чинится сам без человека». After the fault the chain must finish with no HARD
    violation: the system answered every later question, the call stayed alive, no old answer came back, no portion is
    stuck, the log names the cause. RED: every fault class still leaves a HARD violation on the base."""
    failed = []
    for fault in FAULTS6:
        out = _run_drill(fault)
        hard = [v for v in out.violations if v[0] in chaos.HARD]
        if hard:
            failed.append(f'{fault}: {hard[0][0]} {hard[0][2][:120]}')
    assert failed == [], f'the system did not self-heal for: {failed}'


def test_the_drill_records_what_it_ran_and_a_link_to_each_run():
    """Acceptance: «ссылки на прогоны». The outcome of a drill must carry the questions it asked (the run references)
    and a ``run_link`` that names the run (the trace dir the drill wrote). RED: the outcome has no ``run_link``."""
    for fault in FAULTS6:
        out = _run_drill(fault)
        assert out.asked, f'fault {fault}: the drill recorded no asked questions (no links to the runs)'
        assert hasattr(out, 'run_link'), f'fault {fault}: the outcome carries no run_link (no link to the run)'
        assert isinstance(out.run_link, str) and out.run_link, (
            f'fault {fault}: run_link is not a non-empty string: {out.run_link!r}'
        )


def test_the_controller_has_a_drill_entry_point(call):
    """Acceptance: the repair ladder is reachable from the controller. The real ``ControlledMedia`` of the rig must
    expose a ``run_drill`` entry that takes a failure class and returns an outcome with the run links. RED: no such
    entry exists on the base."""
    rig = call(**LIVE_RULES)
    assert hasattr(rig.c, 'run_drill'), (
        'the controller has no run_drill entry: the repair ladder is not reachable from the call'
    )
    outcome = rig.c.run_drill('ear_down')
    assert outcome is not None, 'run_drill returned None'
    assert hasattr(outcome, 'asked') and outcome.asked, 'run_drill outcome carries no asked questions (no links to the runs)'
    rig.close()
