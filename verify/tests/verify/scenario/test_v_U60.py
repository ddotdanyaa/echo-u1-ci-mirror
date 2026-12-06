"""V5 U60: the pointer of the prepared speech. «Указатель по всему сценарию впереди: чтение дальше порции, пересказ по опорным словам, числа и римские цифры, обрезанное последнее слово; пока идёт рассказ, ответы не готовятся; конец выступления».

Backlog (U60, open, 06.12 13:05): what is left is a retelling by the anchor words, no answers prepared during the telling, the end of the speech; the replay: laps on a portion longer than 10 s: 0, model jobs during the telling: 0.
Real ControlledMedia over the rig ``call`` with the speech of the call (``prepare_speech``). The speaker follows his text: he reads it, reads further than the portion, tells it in his own words; ECHO is the prompter that follows
the speaker and never answers him. Not run on the laptop.
"""
from scenario_kit import CALL_SETTINGS, LIVE_RULES, SPEECH, TICK, call, portions, said_final, speech, waiting_portion      # noqa: F401 - call is the fixture


def opened(rig):
    said_final(rig, 'u1', 'Начинаем')
    rig.pump(1.0)
    return portions(SPEECH, CALL_SETTINGS)


def test_reading_further_than_the_portion_moves_the_pointer_past_everything_read(call):
    rig = speech(call(**LIVE_RULES))
    cut = opened(rig)
    assert len(cut) >= 4, 'precondition: the speech has portions'
    said_final(rig, 'u2', cut[0] + ' ' + cut[1])
    assert rig.c.state()['chunk_index'] == 2 and rig.said()[-1] == cut[2], f'two portions were read, the pointer stands on {rig.c.state()["chunk_index"]}, ECHO said {rig.said()[-1]!r}'


def test_a_retelling_by_the_anchor_words_moves_the_pointer_and_asks_the_model_nothing(call):
    rig = speech(call(**LIVE_RULES))
    cut = opened(rig)
    said_final(rig, 'u2', 'ну в общем сегодня разберём точку безубыточности, объём продаж, при котором прибыль нулевая')
    assert rig.fake.runs == [], 'the telling got a job of the model'
    assert rig.c.state()['chunk_index'] >= 2, f'the speaker told the portions 1-3 in his words, the pointer is at {rig.c.state()["chunk_index"]}'
    assert rig.said()[-1] != cut[0] and rig.said()[-1] != cut[1]


def test_nothing_is_prepared_for_the_model_while_the_speaker_tells(call):
    rig = speech(call(**LIVE_RULES))
    cut = opened(rig)
    for n, portion in enumerate(cut[:-1]):
        said_final(rig, f'r{n}', portion)
        rig.pump(0.7)
    assert rig.fake.runs == [], f'{len(rig.fake.runs)} jobs of the model while the speaker told his text'


def test_the_end_of_the_speech_is_the_end_nothing_repeats_and_a_question_is_a_question(call):
    rig = speech(call(**LIVE_RULES))
    cut = opened(rig)
    for n, portion in enumerate(cut):
        said_final(rig, f'r{n}', portion)
        rig.pump(0.7)
    assert rig.c.state()['completed'] is True
    count = len(rig.said())
    rig.pump(30.0)
    assert len(rig.said()) == count, f'the speech is over, ECHO said more: {rig.said()[count:]}'
    said_final(rig, 'q1', 'А что такое маржинальный доход')
    assert len(rig.fake.runs) == 1, 'a question after the speech is a question'
