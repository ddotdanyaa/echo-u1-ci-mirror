"""V1a E08.2: «a tracker of whom the last question was addressed to» is conditional — it may only be built once the pairs of E08.1 are separable by a feature (the backlog row is «отложено до результата E08.1»).

The test measures the pair through the REAL ControlledMedia (the rig ``call``: real wire, real controller, scripted ear/job/cloud on the world's clock): the same words said to a named other person and said bare. The condition of the row is observable — the two members of the pair must leave the controller differently (the named one is another's and has to end in the limited action; the bare one may still be the listener's). While the pair is not separable — the named member still starts a job exactly like the bare one — the addressee tracker must stay conditional, and this guard stays red. It turns green exactly when E08.1 separates the pair by a feature; a "fix" that only silences both members equally keeps the pair inseparable and the guard red.
"""
import pytest

from kind_a_kit import LIVE_RULES, TERM_ANSWER, TERM_QUESTION, TICK, let_jobs_decline, mark, only_the_plan_sounds, plan, said_to_the_room
from test_h3_tempo import call      # noqa: F401 - the fixture

PAIRS = [
    ('Миша, ты зарядку мою не видел?', 'ты зарядку мою не видел?'),
    ('Лена, ты домашку сделала?', 'ты домашку сделала?'),
    ('Паша, а ты как к этому относишься?', 'а ты как к этому относишься?'),
    ('Света, скажи, во сколько завтра выезжаем?', 'скажи, во сколько завтра выезжаем?'),
    ('Коллеги, а вы во сколько завтра выезжаете?', 'а вы во сколько завтра выезжаете?'),
]


def addressee_channels(rig, text):
    """What the controller did with ``text`` on the waiting plan: jobs begun for it, portions said that are not the plan, public lookups, and whether the plan or its cursor moved. The named and bare members of a pair are separable exactly when these channels differ."""
    plan(rig, asked=TERM_QUESTION, answer=TERM_ANSWER)
    before = mark(rig)
    said_to_the_room(rig, 'p1', text)
    rig.pump(TICK)
    jobs = len(rig.fake.runs) - before['runs']
    let_jobs_decline(rig, before['runs'])
    rig.pump(6.0)
    after = mark(rig)
    return (jobs, tuple(only_the_plan_sounds(rig, before)), after['lookups'] - before['lookups'],
            (after['chunks'], after['index']) != (before['chunks'], before['index']))


@pytest.mark.parametrize('named, bare', PAIRS, ids=[p[0][:24] for p in PAIRS])
def test_the_pair_named_against_bare_is_separable_by_a_feature(call, named, bare):
    """E08.2's condition: the same words with a vocative and without must not be one undivided behaviour. The named member is addressed to another person, so it has to end in the limited action (no job of the listener, nothing said, no public lookup, the plan and cursor where they stood); the bare member may still be the listener's own. While the two measure identically the tracker of the addressee would have nothing to read and must stay conditional — the guard is red until E08.1 separates the pair by the addressee channel."""
    named_outcome = addressee_channels(call(**LIVE_RULES), named)
    bare_outcome = addressee_channels(call(**LIVE_RULES), bare)
    assert named_outcome != bare_outcome, (
        f'the pair is still inseparable, the addressee tracker of E08.2 must stay conditional: '
        f'named {named!r} -> {named_outcome}, bare {bare!r} -> {bare_outcome}'
    )
