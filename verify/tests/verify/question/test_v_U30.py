"""V4 U30 (Г механизмы): the local ear gets the QUESTION WORD wrong («кто такое плотность» for «что такое плотность», «то платит ндфл» for «кто платит НДФЛ»): the job prepared on it is thrown away and the sound waits for the cloud's final (~4.0 s from the end of the speech instead of ~2.1 s).

Backlog acceptance: «Пускать в банк утверждение без вопросительного слова, когда остальные слова точно совпадают с записью банка. Тест через ControlledMedia, сцены 202347 и 174016». The decision is NOT a list of words: the content of the question stands, only its interrogative word is wrong or lost, in any of the forms below; the answer is cued from the ear, before the cloud's final, as for a well heard question (``test_h4_ear_first``: rule 2).
The counter-example is the same shape with NO question in it (a statement): nothing is cued before the final. Real ControlledMedia and ShadowEar of the rig ``call``. Not run on the laptop.
"""
import pytest

import helpers_s6_state as S
from question_kit import TICK, call      # noqa: F401 - call is the fixture
from test_h4_ear_first import SILENCE, final, speaks

# (what the ear heard, what the cloud's final says, the answer of the job)
EAR_MISSED = [
    ('кто такое плотность', 'Что такое плотность', 'Плотность — масса вещества в единице объёма.'),
    ('это такое инерция', 'Что такое инерция', 'Инерция — свойство тела сохранять скорость.'),
    ('то платит ндфл', 'Кто платит НДФЛ', 'НДФЛ платит физическое лицо, доход которого облагается налогом.'),
    ('такое амортизация', 'Что такое амортизация', 'Амортизация — постепенный перенос стоимости на расходы.'),
]
STATEMENTS = ['плотность воды у нас сегодня довольно высокая', 'инерция меня на этой неделе совсем одолела']


@pytest.mark.parametrize('heard, said_by_the_cloud, answer', EAR_MISSED)
def test_the_question_word_the_ear_got_wrong_does_not_throw_the_answer_away(call, heard, said_by_the_cloud, answer):
    rig = call(fast_text='on', ear_release='on')
    ended = speaks(rig, heard, speech=1.0, turn='u1', announced=0.5)
    assert rig.fake.runs, f'U30: no job was prepared on the ear\'s {heard!r}: the words of the question stand, only its question word is wrong'
    rig.pump(SILENCE)
    rig.job_says(0, answer)
    rig.pump(TICK * 2)
    assert any(answer.split()[0] in text for text in rig.said()), f'U30: the ready answer is not cued before the cloud\'s final: {rig.said()}'
    assert rig.cues()[0].t - ended <= SILENCE + 0.6, 'U30: the answer came late'
    first = rig.cues()[0]
    final(rig, 'u1', said_by_the_cloud)
    rig.pump(0.5)
    assert not first.cleared, 'U30: the final threw the cued answer away'
    assert sum(answer.split()[0] in text for text in rig.said()) == 1, f'U30: the answer sounds twice: {rig.said()}'


@pytest.mark.parametrize('heard', STATEMENTS)
def test_a_statement_with_the_same_words_opens_nothing_before_the_final(call, heard):
    rig = call(fast_text='on', ear_release='on')
    speaks(rig, heard, speech=1.0, turn='u1', announced=0.5)
    rig.pump(SILENCE)
    if rig.fake.runs:
        rig.job_says(0, 'Плотность — масса в единице объёма.')
    rig.pump(TICK * 4)
    assert rig.said() == [], rig.said()
