"""V6 R31-6: «повтори последние N слов» works in every call: ``repeat_rule`` (the owner's rule of repeats and of the landmark commands) is not a profile switch any more. Decision of the coordinator (06 Dec, P2):
the working profile of the owner already has the rule on; the key leaves ``settings.DEFAULTS`` and ``CONTROLLER_KEYS``, the controller is under the rule always. Dictation (``dictation``: a mode said by voice «диктуй медленно») is
a separate row of U94.8 and stays as it is. Drives the real ControlledMedia through the rig of ``tools/replay/repeat_scenes`` with NO key of the rule given. Not a measurement of a call."""
import logging
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from echo_sync import settings                              # noqa: E402
from tools.replay import repeat_scenes as R                 # noqa: E402

ASK, PORTIONS = R.ANSWERS[2]


@pytest.fixture(autouse=True)
def quiet():
    logging.disable(logging.CRITICAL)
    yield
    logging.disable(logging.NOTSET)


@pytest.fixture
def rig():
    rig = R.make_rig({})
    rig.asks('q1', ASK, 0, ' '.join(PORTIONS))
    rig.pump(0.5)
    yield rig
    rig.close()
    rig._mp.undo()


def said_after(rig, text, within=4.0):
    mark = len(rig.cues())
    R.utter(rig, text)
    rig.pump(within)
    return [c.text for c in rig.cues()[mark:]]


def test_the_key_of_the_rule_is_gone():
    assert 'repeat_rule' not in settings.DEFAULTS
    assert 'repeat_rule' not in settings.CONTROLLER_KEYS
    assert 'repeat_rule' not in settings.resolve({})


def test_the_last_three_words_are_said_again_in_a_call_with_no_profile_key(rig):
    got = said_after(rig, 'повтори последние три слова')
    assert got == ['облагаемый доход гражданина.'], got
    assert (rig.c.state() or {}).get('chunk_index') == 0, 'the cursor stays on the portion'
