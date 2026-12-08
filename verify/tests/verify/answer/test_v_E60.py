"""V3 E60: a job on the ear's text without the form of a question — the ear's text is a whole utterance and the early lookup prepares it even when the words are not a question («курс доллара банка россии», not «какая сейчас …?»). The backlog's acceptance is «доля принятых заделов»: a share of the ear's texts is accepted, not only the ones the classifier already calls a question.

Real ControlledMedia and wire (rig ``call`` of test_h3_tempo with the ear feed on — ``rig.w.wire.early.enabled`` is the coordinator's switch, on for this test only). The ear's text reaches the feed through the real ShadowEar (``rig.worker.heard`` inside ``speaks``); the clock is the world's. No number here is a measurement of a call, a laptop or a phone. Not run on the laptop."""
import pytest

from answer_kit import call
from test_h4_ear_first import speaks              # noqa: F401
from test_h7 import WIDE                          # noqa: F401

QUIET = 0.45         # the ear's text has stood for EAR_FEED_SETTLE_SECONDS (a question is often cut by a breath)


@pytest.fixture
def feed(call):
    """A call with the fast channel and the ear feed on: the early lookup may prepare the ear's text."""
    def make(**profile):
        rig = call(**{'fast_text': 'on', **profile})
        rig.w.wire.early.enabled = True
        return rig
    return make


def test_the_ears_text_without_question_form_is_accepted_as_a_prefetch(feed):
    """Acceptance «доля принятых заделов»: the ear's text «курс доллара банка россии» has no question form (no question word, no «?»);
    it is a whole public utterance of four words the cloud's open turn does not contradict. The ear feed must accept it — the early
    lookup is prepared (a lookup call) and nothing is said before the final. RED: the feed currently rejects it (no lookup)."""
    rig = feed(**WIDE)
    speaks(rig, 'курс доллара банка россии', turn='u1', announced=1.0, speech=1.5, partial='Курс')
    rig.pump(QUIET)
    assert rig.w.lookup_calls, 'E60: the ear text without question form was not accepted as a prefetch'
    assert rig.said() == []


def test_the_accepted_share_counts_question_form_and_non_question_form_alike(feed):
    """Acceptance «доля принятых заделов»: of the ear texts the feed judges, the share accepted must not be zero for the non-question ones.
    Two whole public utterances — one with question form, one without — both reach the early lookup."""
    rig = feed(**WIDE)
    speaks(rig, 'какая сейчас ключевая ставка банка россии', turn='u1', announced=1.0, speech=1.5, partial='Какая сейчас')
    rig.pump(QUIET)
    accepted_question = len(rig.w.lookup_calls)
    speaks(rig, 'курс доллара банка россии', turn='u2', announced=1.0, speech=1.5, partial='Курс')
    rig.pump(QUIET)
    assert accepted_question >= 1, 'precondition: the question form is accepted'
    assert len(rig.w.lookup_calls) > accepted_question, (
        'E60: the non-question ear text was not accepted — the share of accepted prefetches is only the question form'
    )
