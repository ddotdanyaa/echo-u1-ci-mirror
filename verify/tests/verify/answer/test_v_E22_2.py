"""V3 E22.2: the written answer to the owner «почему две секунды» needs the latency chain broken down by its links per job (after_ear_ms, ttft_ms AND cue_ms — the звено from the first text to the first sound), the journal must mark which arm the job ran under (prepare_wide: the condition of arm C, absent for arm A), and one input must carry all three arms. Real ControlledMedia and wire (rig ``call`` with ``prepare_wide`` on). Not run on the laptop."""
import helpers_s6_state as S
from answer_kit import TICK, WIDE, call, journal, lines      # noqa: F401


def test_the_fast_job_line_carries_the_link_from_first_text_to_first_sound(call):
    """The journal's fast_job line must carry ``cue_ms``: the time from the job's first text to the cue that said it — the звено the breakdown needs."""
    rig = call(**WIDE)
    notes = journal(rig)
    rig.says('кто написал войну и мир', speech=1.5)
    rig.w.feed(S.turn_done('u1', 'user', 'Кто написал Войну и мир'))
    rig.pump(TICK)
    rig.job_says(0, 'Толстой.')
    rig.job_ends(0)
    rig.pump(TICK * 3)
    jobs = lines(notes, 'fast_job')
    assert jobs, 'no job was accounted in the trace'
    assert all('cue_ms' in line for line in jobs), f'the fast_job line has no cue_ms (the звено from text to sound): {jobs}'


def test_the_fast_job_line_marks_the_arm_it_ran_under(call):
    """Arm A must be labelled with its conditions: the fast_job line must carry the ``prepare_wide`` flag of the profile the job ran under."""
    rig = call(**WIDE)
    notes = journal(rig)
    rig.says('кто написал войну и мир', speech=1.5)
    rig.w.feed(S.turn_done('u1', 'user', 'Кто написал Войну и мир'))
    rig.pump(TICK)
    rig.job_says(0, 'Толстой.')
    rig.job_ends(0)
    rig.pump(TICK * 3)
    jobs = lines(notes, 'fast_job')
    assert jobs, 'no job was accounted in the trace'
    assert all('prepare_wide' in line for line in jobs), f'the fast_job line does not mark the arm (prepare_wide): {jobs}'
