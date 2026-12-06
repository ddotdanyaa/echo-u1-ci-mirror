"""E06.1: the sweep of the ear's silence window counts what the window costs the people who are NOT the listener: a cue sounding over the speech of another voice (a stranger in the room) is a FALSE one on a stranger.

``tools.replay.hold_sweep.measure`` gets ``false_stranger`` (cues heard from the start to the end of a stranger's utterance, ``kind == 'stranger'``) and ``strangers`` (how many such utterances); ``table`` sums them into the column
``false_stranger_rate`` and the markdown table names it «ложные на чужих». Pure function of the product's tool on a fake outcome (the shape of tests/test_hold_sweep.py); the stand's own run is not needed. Not run on the laptop."""
from tools.replay import hold_sweep as H


class U:
    def __init__(self, kind, onset, offset):
        self.kind, self.onset, self.offset = kind, onset, offset


def _outcome(said, cues):
    class Out:
        crash = None
        jobs = []
    Out.said = said
    Out.cues = [(t, 'a', 1, 0, (), False, False, 1) for t in cues]
    return Out


def test_a_cue_over_a_strangers_speech_is_counted_and_one_after_it_is_not():
    over, clear = U('stranger', 2.0, 4.0), U('stranger', 10.0, 12.0)
    m = H.measure(_outcome([over, clear], [3.0, 13.0]), [], 40.0)
    assert m.get('strangers') == 2 and m.get('false_stranger') == 1, m


def test_the_listeners_own_questions_are_not_strangers():
    q = U('question', 2.0, 4.0)
    m = H.measure(_outcome([q], [3.0]), [], 40.0)
    assert m.get('strangers') == 0 and m.get('false_stranger') == 0, m


def test_the_table_and_its_markdown_carry_the_column_of_the_false_on_strangers():
    name = H.CONFIGS[0][0]
    row = H.measure(_outcome([U('stranger', 2.0, 4.0), U('stranger', 10.0, 12.0)], [3.0]), [], 40.0) | {'seed': 1, 'config': name}
    summary = H.table([row])
    assert summary[0].get('false_stranger_rate') == 0.5, summary
    assert 'ложные на чужих' in H.markdown(summary, 1, 40.0)
