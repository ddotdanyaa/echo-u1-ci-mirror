"""E60 — the ear's prefetch accepts a text without a question form («доля принятых заделов»).

The ear hears a full utterance whose text is no question (no question word, no «?»);
the cloud's open turn has only its head so far. The ear feed must still hand that
text to the early lookup (a lookup is prepared, nothing is said). RED on the
current code: ``prefetch_candidate`` refuses such a text, so no lookup is made."""
import pytest

from answer_kit import call, TICK                                   # noqa: F401 - call is the fixture
from echo_sync.native_prefetch import question_key
from test_h4_ear_first import speaks


@pytest.fixture
def rig(call):
    """A call with the fast text channel and the early lookup switch on."""
    r = call(**{'fast_text': 'on'})
    r.w.wire.early.enabled = True
    return r


EAR_TEXT = 'курс доллара банка россии'       # no question word, no «?» — a plain utterance


def test_v_E60_non_question_ear_text_is_accepted(rig):
    """Acceptance «доля принятых заделов»: the ear's text is no question, yet the ear feed prepares it as a lookup.
    The lookup that is prepared must be the ear's own text (not the cloud's partial head), and nothing is said before the final."""
    speaks(rig, EAR_TEXT, turn='u1', announced=1.0, speech=1.5, partial='Курс')
    rig.pump(0.45)

    assert rig.w.lookup_calls, 'E60: the ear text without a question form was not accepted as a prefetch'
    assert question_key(rig.w.lookup_calls[0]) == question_key(EAR_TEXT), \
        'E60: the prepared lookup must be the ear text, not the cloud partial'
    assert rig.said() == [], 'E60: a prefetch says nothing before the final'
