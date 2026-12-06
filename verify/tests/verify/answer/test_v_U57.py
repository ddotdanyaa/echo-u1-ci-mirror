"""V3 U57: the trace names the task of the model: the ``fast_job`` line carries ``asked`` = the words the job was begun for (the last 300 characters, as ``fast_refused`` tells its ``asked``), so a slow or wrong job can be read against the question it had.

Real ControlledMedia and wire (rig ``call`` with ``prepare_wide``, the scene of test_v_E57). Not run on the laptop."""
from answer_kit import TICK, WIDE, call, job_answers, journal, lines      # noqa: F401


def test_the_job_line_of_the_trace_says_what_the_job_was_asked(call):
    rig = call(**WIDE)
    notes = journal(rig)
    rig.says('кто написал войну и мир', speech=1.5)
    job_answers(rig, 0, 'Лев Толстой.')
    rig.pump(TICK * 3)
    jobs = lines(notes, 'fast_job')
    assert jobs, 'no job was accounted in the trace'
    asked = jobs[-1].get('asked', '')
    assert 'войну и мир' in asked, f'the line of the job does not say what it was asked: {jobs[-1]}'
