"""V1 E91 (backlog 1309): the law word for word through the controller. Acceptance of the row: a scene «an article word for word -> the next portion -> from which word» through the real ControlledMedia over
a small base of articles built by ``law_base`` (the page markup of tests/helpers_law, the code of the product parses and stores it); the text said is the text of the base, no job of the model is asked. Real
ControlledMedia, NativeMediaSocket and FastText (rig ``call``). Not run on the laptop. A red test is a defect card for the family A (answer)."""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'portion'))      # the kit of the family P: the rig ``call``
import helpers_law as HL
import helpers_s6_state as S
from echo_sync import law_base as lb
from portion_kit import LIVE_RULES, TICK, call, index      # noqa: F401 - call is the fixture

ASKED = 'статья 81 ТК'


def words(text):
    return re.sub(r'[^\w\s]', ' ', str(text).lower().replace('ё', 'е')).split()


@pytest.fixture
def base(tmp_path):
    path = str(tmp_path / 'law.sqlite')
    HL.build(path)
    lb.use(path)
    yield path
    lb.use(None)


def say(rig, uid, text):
    rig.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    rig.w.feed(S.turn_done(uid, 'user', text))
    rig.pump(TICK * 2)


def test_an_article_is_said_word_for_word_with_no_job_of_the_model(call, base):
    rig = call(**LIVE_RULES)
    say(rig, 'u1', ASKED)
    rig.pump(2.0)
    want = words(lb.lookup(ASKED, today='2026-11-05'))
    got = words(rig.cues()[0].text) if rig.cues() else []
    assert got, 'the first portion of the article is said'
    assert got == want[:len(got)], ('the portion is the text of the base, word for word', got, want[:len(got)])
    assert not rig.fake.runs, 'a law article is no question for the model'


def test_after_the_next_the_portion_goes_on_in_the_same_text(call, base):
    rig = call(**LIVE_RULES)
    say(rig, 'u1', ASKED)
    rig.pump(0.3)           # inside the wait of the auto repeat: the second cue below is the answer to «дальше», not a repeat
    want = words(lb.lookup(ASKED, today='2026-11-05'))
    first = rig.cues()[0].text
    say(rig, 'u2', 'дальше')
    rig.pump(0.3)
    assert len(rig.cues()) >= 2, 'the next portion is said after «дальше»'
    got = words(first) + words(rig.cues()[1].text)
    assert got == want[:len(got)], ('the second portion goes on in the text of the base', got, want[:len(got)])


def test_which_word_it_starts_with_is_answered_from_the_base(call, base):
    rig = call(**LIVE_RULES)
    say(rig, 'u1', ASKED)
    rig.pump(2.0)
    first = rig.cues()[0].text
    cues = len(rig.cues())
    say(rig, 'u2', 'с какого слова начинается')
    rig.pump(2.0)
    want = lb.lookup('с какого слова начинается', [first])
    assert want, 'the base knows the answer to «с какого слова» after the portion'
    assert len(rig.cues()) > cues and words(rig.cues()[cues].text)[:2] == words(want)[:2], ('the controller says what the base answers', [c.text for c in rig.cues()[cues:]], want)


def test_the_base_reads_the_article_from_a_question_in_the_history_too(base):
    """What the controller passes as history is the QUESTIONS of the call (cm_kind._reference), not the answers: «с какого слова» after «статья 81 ТК» must find the article in them."""
    got = lb.lookup('с какого слова начинается', [ASKED], today='2026-11-05')
    assert got and 'Трудовой договор может' in got, got
