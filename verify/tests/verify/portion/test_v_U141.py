"""V4 U141 (U-new-11, P0): the writing mode. The portion is repeated while the owner writes, and the speech tells «пишу» from «говорю» with no command: the portion comes whole in the silence of the hand, the last word said
opens the next, nothing else does. Backlog acceptance: a replay with a sheet: the portion repeats until the last word is said and goes on; false steps 0 on 20 questions. The key ``dictation_cycle`` is gone (a behaviour key).

Real ControlledMedia, ShadowEar, NativeMediaSocket (rig ``call``) over an answer of three portions. Not run on the laptop. A red test is a defect card for the family T (the terms).
"""
import pytest

from portion_kit import call, index, moved, rig_of, utter      # noqa: F401 - call is the fixture
from test_repeat_cases import ASK, P1, P2, P3

QUESTIONS = ['а как это пишется', 'подожди секунду я не успеваю', 'что значит хлорофилл', 'а зачем это нужно', 'это будет на экзамене', 'можно я задам вопрос',
             'а кто это придумал', 'а есть другой пример', 'сколько это займёт времени', 'а почему именно так', 'как это проверить', 'а где про это почитать',
             'это точно правильно', 'а в учебнике так же', 'давайте обсудим это позже', 'нам это пригодится', 'а что будет если не писать', 'какая у нас следующая тема',
             'у кого есть ручка', 'как у вас дела']


def sheet(call):
    rig = rig_of(call)
    rig.asks('u1', ASK, 0, f'{P1} {P2} {P3}')
    assert rig.said() == [P1]
    return rig


def test_the_settings_have_no_key_of_the_writing_cycle():
    from echo_sync import settings
    assert 'dictation_cycle' not in settings.DEFAULTS, 'the writing mode is not a key: it is read from the speech'
    assert 'dictation_cycle' not in settings.CONTROLLER_KEYS


def test_the_portion_comes_again_while_he_writes_and_the_last_word_said_goes_on(call):
    rig = sheet(call)
    rig.pump(9.0)
    assert rig.said().count(P1) >= 3, f'while he writes the portion must come again whole: {rig.said()}'
    assert P2 not in rig.said(), 'silence moved the cursor'
    rig.says('в листьях', speech=0.6)
    rig.pump(0.8)
    assert rig.said()[-1] == P2, f'the last word of the portion said: the next one must follow at once: {rig.said()}'
    rig.pump(9.0)
    assert rig.said().count(P2) >= 3, f'the second portion must come again whole while he writes: {rig.said()}'
    rig.says('водород', speech=0.6)
    rig.pump(0.8)
    assert rig.said()[-1] == P3, f'the last word of the second portion: the third must follow: {rig.said()}'


@pytest.mark.parametrize('question', QUESTIONS, ids=[str(n) for n in range(20)])
def test_a_question_asked_while_he_writes_is_no_step_of_the_sheet(call, question):
    rig = sheet(call)
    rig.pump(0.5)
    utter(rig, question, speech=1.4, turn='u2', final=question)
    rig.pump(1.5)
    assert P2 not in rig.said() and P3 not in rig.said(), f'a false step on «{question}»: {rig.said()}'
