"""V4 E35.1 (P1, F9 of the fuzz ``a1-fuzz``, seed 52): the OLD answer sounds AFTER a new question whose final was lost (the cloud gave no final, the ear took the new speech for no question; ``mismatch_policy_silent``). About 11 % of the modelled conversations.

Backlog acceptance: «тест сида 52 через ControlledMedia: старый ответ не звучит после нового вопроса»; invariant A2 «старый ответ после нового вопроса».
The scene: an answer of several portions is in play (the first said); the speaker asks something NEW (the ear writes it, the cloud announces the turn); the final never comes. Whatever the timers and the silence do after it, no portion of the OLD answer is said again after the new speech began. The new speech takes several forms (one class: it is not read as a question by its words), so no list of phrases closes it.
The counter-example: with no new speech the old answer's own repeat timers are NOT the defect (they are the product's: the check there is that the test sees the old answer at all). Real ControlledMedia (rig ``call``, the profile of the working call). Not run on the laptop.
"""
import pytest

import helpers_s6_state as S
from question_kit import LIVE_RULES, TICK, call, plan      # noqa: F401 - call is the fixture

OLD_Q = 'А в месяце двадцать два рабочих дня по восемь часов, сколько часов за месяц'
OLD_A = 'За месяц получается сто семьдесят шесть часов. Это двадцать два дня по восемь часов. Считаем только рабочие дни.'
OLD_WORDS = ('сто семьдесят шесть', 'двадцать два дня', 'рабочие дни')
NEW_SPEECH = [
    'расскажите мне про амортизацию основных средств в налоговом учёте организации',
    'ну вот теперь хочется понять как вообще работает упрощённая система налогообложения для малого бизнеса',
    'планёрки нужны команде чтобы согласовать работу и быстро увидеть проблемы объясните зачем это',
]


def old_said(rig, since):
    return [t for t in rig.said()[since:] if any(w in t.lower() for w in OLD_WORDS)]


@pytest.mark.parametrize('new_speech', NEW_SPEECH)
def test_the_old_answer_does_not_sound_after_a_new_speech_whose_final_is_lost(call, new_speech):
    rig = call(**LIVE_RULES)
    plan(rig, asked=OLD_Q, answer=OLD_A)
    rig.pump(1.0)
    since = len(rig.said())
    rig.w.feed(S.turn_created('u2', 'user', new_speech.split()[0]))
    rig.says(new_speech, speech=2.5)
    rig.pump(45.0)
    assert old_said(rig, since) == [], f'E35.1: the old answer sounds after the new speech {new_speech!r}: {rig.said()[since:]}'


def test_the_scene_is_not_vacuous_the_old_answer_does_come_back_on_its_own_timers_when_nobody_speaks(call):
    """The control: with no new speech the old answer's own repeat timers say its words again, so a silence of the old answer in the test above is the product's act, not the test's blindness."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=OLD_Q, answer=OLD_A)
    rig.pump(1.0)
    since = len(rig.said())
    rig.pump(45.0)
    assert rig.said()[since:], 'precondition: the timers of the old answer say something in 45 s of silence'
