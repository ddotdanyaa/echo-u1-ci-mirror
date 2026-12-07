"""V3 U78: a component of the call that is out is not swallowed in silence: when the text channel begins a job and one of the parts that dress its request raises (the language line, the carry, the recap, the history, the instructions), the trace has a
``degraded`` line with ``part`` (which one) and ``error`` (the class of the exception, no text), and the job still goes with the brain alone.

Real ControlledMedia and wire (rig ``call`` with ``prepare_wide``). Not run on the laptop."""
import pytest

import helpers_s6_state as S
from answer_kit import TICK, WIDE, call, job_answers, journal, lines, texts      # noqa: F401


def _boom():
    raise RuntimeError('component is out')


@pytest.mark.parametrize('part', ['carry', 'recap', 'lang_line'])
def test_a_part_that_raises_is_named_in_the_trace_and_the_job_still_answers(call, part):
    rig = call(**WIDE)
    notes = journal(rig)
    setattr(rig.fast, part, _boom)
    rig.says('кто написал войну и мир', speech=1.5)
    rig.w.feed(S.turn_done('u1', 'user', 'Кто написал «Войну и мир»?'))
    rig.pump(TICK)
    job_answers(rig, 0, 'Лев Толстой.')
    rig.pump(TICK * 3)
    degraded = lines(notes, 'degraded')
    assert any(line.get('part') == part and line.get('error') == 'RuntimeError' for line in degraded), f'{part}: the trace does not say it is out: {degraded}'
    assert texts(rig) == ['Лев Толстой.'], 'the job must still answer with the brain alone'
