"""V4 U36 (P0, ROOT-3, call of 9 Nov 20:54): the ear heard «122», the cloud «322»: the answer was published by the number of one of them, confidently. The ear is wrong in a number in about every sixth final.

Backlog acceptance: «при расхождении чисел уха и облака справочный ответ не публиковать уверенно (переспрос / оба варианта)»; the scene 205452 through ControlledMedia.
Here the reference the base knows (the articles of the Tax Code of ``test_h4_ear_first``): the ear says one article number, the cloud's final another. What is said AFTER the final is either a re-ask (a question) or an answer that names BOTH numbers («если 21: …»); a bare answer for one of them is the defect. It must not be silent either (the call always answers).
The counter-example: the ear and the cloud agree (any final of the same reference): the plain answer stays and nothing is added. No phrase is fixed: the form is read by the numbers the cue names. Real ControlledMedia (rig ``call``). Not run on the laptop.
"""
import pytest

from answer_kit import TICK, call      # noqa: F401 - call is the fixture
from echo_sync.controlled_media import ControlledMedia
from test_h3_tempo import ASKED, HEAD
from test_h4_ear_first import EAR_17, EAR_21, FINAL_21, HEAD_21, final, speaks

DISAGREE = [(EAR_17, 'Статья 21 Налогового кодекса', {'#17', '#21'}), (EAR_21, 'Статья 17 Налогового кодекса', {'#17', '#21'})]
AGREE = [(EAR_17, ASKED, HEAD), (EAR_21, FINAL_21, HEAD_21)]


def numbers_of(text):
    return {atom for atom in ControlledMedia._protected_atoms(text)[0] if atom.startswith('#')}


def hedged(text, both):
    return '?' in text or both <= numbers_of(text)


@pytest.mark.parametrize('heard, final_text, both', DISAGREE)
def test_the_numbers_of_the_ear_and_the_cloud_differ_no_confident_answer_is_published(call, heard, final_text, both):
    rig = call(fast_text='on')
    speaks(rig, heard, turn='u1', announced=3.1, speech=3.15)
    before = len(rig.said())
    final(rig, 'u1', final_text)
    rig.pump(6.0)
    new = rig.said()[before:]
    assert new, 'U36: the numbers differ and nothing was said after the final: the call must re-ask or name both'
    bare = [text for text in new if not hedged(text, both)]
    assert not bare, f'U36: the ear said {heard!r}, the cloud {final_text!r}: a confident answer for one number was published: {bare}'


@pytest.mark.parametrize('heard, final_text, head', AGREE)
def test_when_the_witnesses_agree_the_plain_answer_stays_and_nothing_is_added(call, heard, final_text, head):
    rig = call(fast_text='on')
    speaks(rig, heard, turn='u1', announced=3.1, speech=3.15)
    final(rig, 'u1', final_text)
    assert rig.said() == [head], rig.said()
