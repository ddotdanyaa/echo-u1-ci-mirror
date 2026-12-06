"""V3 E05.1: the call trace says how deep the text channel's queue was when a job began: ``fast_job`` carries ``depth`` = the jobs of the channel still open (the one kept beside, the one on the final) at the start of this job, itself not counted.

Real ControlledMedia and wire (rig ``call`` with ``prepare_wide``, the scene of test_v_E57). A job begun with nothing open has depth 0; a job begun while the ear's job is still kept has depth 1. Not run on the laptop."""
import helpers_s6_state as S
from answer_kit import TICK, WIDE, call, job_answers, journal, lines, texts      # noqa: F401


def _jobs_of_two_questions(call):
    rig = call(**WIDE)
    notes = journal(rig)
    rig.says('кто написал войну и мир', speech=1.5)         # the ear's job: nothing open before it
    rig.w.feed(S.turn_done('u1', 'user', 'Кто написал Анну Каренину'))     # another question: the first job is kept, the second begins beside it
    rig.pump(TICK)
    rig.fake.run(0).say('Толстой.')
    job_answers(rig, rig.fast.count - 1, 'Лев Толстой.')
    rig.pump(TICK * 3)
    return rig, notes


def test_every_job_line_of_the_trace_tells_the_depth_of_the_channel_at_its_start(call):
    rig, notes = _jobs_of_two_questions(call)
    jobs = lines(notes, 'fast_job')
    assert jobs, 'no job was accounted in the trace'
    assert all('depth' in line for line in jobs), f'the line of a job has no depth: {jobs}'


def test_the_job_begun_beside_a_kept_one_has_depth_one_and_the_first_has_none_before_it(call):
    rig, notes = _jobs_of_two_questions(call)
    depth = {line['job']: line.get('depth') for line in lines(notes, 'fast_job')}
    assert len(depth) >= 2, depth
    first, last = min(depth), max(depth)
    assert depth[first] == 0 and depth[last] == 1, depth
