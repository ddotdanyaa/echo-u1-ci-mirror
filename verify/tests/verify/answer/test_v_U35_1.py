"""V4 U35.1 (P0, remainder of U35, journal 20261109-205157): (a) the rule h29/h31 ``_talk_no_question`` wipes the model's SUBSTANTIVE answer to a long question with no interrogative word; (b) a single refusal of the model closes the question although the cloud answered (design H2).

Backlog acceptance: (a) the substantive answer to a long question without a question word reaches the cue; (b) one model's refusal does not close a question the cloud has answered. Through ControlledMedia.
(a) Several long questions of one class (no interrogative word, a request or a topic at the end) get their answer; the counter-example is a long STATEMENT (a story of the speaker), where the job's «—» («no question») leaves the room silent. (b) The job refuses («—» or its channel breaks) and the cloud then answers: the answer is not lost. No phrase list: the shapes differ. Real ControlledMedia (rig ``call``, the profile of the working call). Not run on the laptop.
"""
import pytest

from answer_kit import LIVE, TICK, asked, call, cloud, fails, job_answers, texts      # noqa: F401 - call is the fixture
from test_h6 import job_declines

LONG_NO_WORD = [
    ('ну вот хочу узнать срок уплаты налога на имущество организаций за прошлый год по общей системе налогообложения', 'Срок уплаты налога на имущество — не позднее двадцать восьмого февраля.'),
    ('объясните порядок подачи декларации по НДС если организация применяет общую систему и сдаёт отчётность каждый квартал', 'Декларация по НДС подаётся ежеквартально, до двадцать пятого числа.'),
    ('подскажите размер штрафа за несвоевременную сдачу расчёта по страховым взносам для юридического лица за один месяц', 'Штраф — пять процентов от суммы взносов за каждый месяц просрочки.'),
]
STORY = 'я вчера ходил в магазин и купил хлеб молоко и ещё всякие разные продукты потому что дома было совсем пусто'


@pytest.mark.parametrize('said, answer', LONG_NO_WORD)
def test_a_substantive_answer_to_a_long_question_without_a_question_word_reaches_the_cue(call, said, answer):
    rig = call(**LIVE)
    asked(rig, said)
    rig.pump(0.4)
    assert rig.fast.count, 'U35.1 (a): no job was asked about the long question'
    job_answers(rig, 0, answer)
    rig.pump(TICK * 4)
    assert answer.split()[0] in ' '.join(texts(rig)) and answer.split()[1] in ' '.join(texts(rig)), f'U35.1 (a): the substantive answer was wiped: {texts(rig)}'


def test_a_long_story_with_no_question_stays_silent_when_the_job_says_there_is_none(call):
    rig = call(**LIVE)
    asked(rig, STORY)
    rig.pump(0.4)
    if rig.fast.count:
        job_declines(rig, 0)
    rig.pump(TICK * 6)
    assert texts(rig) == [], texts(rig)


@pytest.mark.parametrize('refusal', ['declines', 'fails'])
def test_one_refusal_of_the_model_does_not_close_a_question_the_cloud_answered(call, refusal):
    rig = call(**LIVE)
    asked(rig, 'Когда платить налог на имущество организаций за прошлый год')
    cloud(rig, 'a1', 'Налог на имущество платят до двадцать восьмого февраля.')
    if refusal == 'declines':
        job_declines(rig, 0)
    else:
        fails(rig, 0)
    rig.pump(TICK * 10)
    spoken = ' '.join(texts(rig))
    assert 'двадцать восьмого' in spoken or rig.fast.count >= 2, f'U35.1 (b): one refusal closed the question, the cloud\'s answer is lost: said={texts(rig)}, jobs={rig.fast.count}'
