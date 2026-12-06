"""V2 U153 (U-new-23, P1): tell a repeat of the question, a request to hear again and a new question apart. Backlog acceptance: a set of 20 utterances «repeat / hear again / new» through ControlledMedia, >=18 right; no new
generation on «hear again». Owner 15.11 18:39: «а если я скажу не а пример, а ну пример или и пример?»: the class, not the phrases: «а пример», «ну пример» and «и пример» go the same way, in one set.

Real ControlledMedia, ShadowEar, NativeMediaSocket (rig ``call``) over an answer in play: what the controller did with the utterance is read from the job's requests (a new generation) and from what was said (the portion again).
«repeat of the question» = the question said again in the same words: the answer in play is given again, nothing is generated. Not run on the laptop. A red test is a defect card for the family K (the judge).
"""
import pytest

from question_kit import LIVE_RULES, call, plan, user_turn      # noqa: F401 - call is the fixture
from test_h5_live import ACCOUNT, MATERIALS

AGAIN = ['не расслышал', 'повтори', 'ещё раз пожалуйста', 'что?', 'не понял, повтори', 'можно ещё раз']
REPEAT = [ACCOUNT, 'я повторю вопрос: ' + ACCOUNT.lower()]
NEW = ['расскажи про амортизацию', 'а пример', 'ну пример', 'и пример', 'а какая ставка налога', 'а почему так', 'а подробнее', 'как отразить продажу товара',
       'что такое дебет', 'а сколько это стоит', 'приведи пример', 'а теперь про НДС']
SET = [(t, 'again') for t in AGAIN] + [(t, 'repeat') for t in REPEAT] + [(t, 'new') for t in NEW]


def outcome(rig, text):
    """What the controller made of ``text`` said over the answer in play: ``new`` (a new job was asked), else ``again`` (the portion said once more), else ``nothing``."""
    rig.c.max_auto_repeats = 0
    rig.pump(1.0)
    jobs, said = len(rig.fake.runs), len(rig.said())
    user_turn(rig, 'u9', text)
    rig.pump(2.0)
    if len(rig.fake.runs) > jobs:
        return 'new'
    return 'again' if len(rig.said()) > said else 'nothing'


def played(call, text):
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    return outcome(rig, text)


def test_twenty_utterances_are_classed_right_at_least_eighteen(call):
    assert len(SET) == 20
    wrong = []
    for text, kind in SET:
        got = played(call, text)
        if (got == 'new') != (kind == 'new') or (kind != 'new' and got != 'again'):
            wrong.append((text, kind, got))
    assert len(wrong) <= 2, f'{20 - len(wrong)} of 20 right (>=18 wanted); wrong: {wrong}'


@pytest.mark.parametrize('text', AGAIN, ids=lambda t: t.replace(' ', '_'))
def test_a_request_to_hear_again_makes_no_new_generation(call, text):
    got = played(call, text)
    assert got != 'new', f'«{text}» is a request to hear again: a new generation was asked'
    assert got == 'again', f'«{text}»: the portion was not said once more'


def test_a_primer_in_any_of_the_three_forms_is_one_class(call):
    got = {t: played(call, t) for t in ('а пример', 'ну пример', 'и пример')}
    assert set(got.values()) == {'new'}, f'«а пример / ну пример / и пример» must go the same way, as a new question: {got}'
