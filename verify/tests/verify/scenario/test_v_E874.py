"""V5 E874: a sheet of paper with questions. «Вот мне бумажку дали с вопросом, я вот там вопрос начинаю говорить, и вот начинаю потом его переписывать». The speaker reads the question aloud, then writes the answer by hand.

Backlog (E874, open, 06.12; owner 25.11 ~20:33): «вопрос, прочитанный своим голосом, даёт ответ; порции при молчании с письмом не перескакивают и не повторяются с начала; следующий прочитанный вопрос закрывает прежний».
Real ControlledMedia over the job of the rig ``call``; the hand writes under the pen (dictation on, said as the owner says it: «диктуй медленно»). The job's answer is scripted. Not run on the laptop.
"""
from scenario_kit import LIVE_RULES, PAPER_A, PAPER_Q, TICK, answered, call, chunks, job_input, started, user_turn      # noqa: F401 - call is the fixture

NEXT_Q = 'Назовите виды страхования'
NEXT_A = 'Страхование бывает личное и имущественное.'


def reads_the_sheet(rig):
    user_turn(rig, 'd0', 'Диктуй медленно')
    user_turn(rig, 'u1', PAPER_Q)
    assert started(rig, 0), 'the question read off the sheet got no job'
    answered(rig, 0, PAPER_A)
    cut = chunks(rig)
    assert len(cut) >= 2 and rig.said()[-1] == cut[0], f'precondition: the answer is in portions and the first is said: {cut} {rig.said()}'
    return cut


def test_a_question_read_off_the_sheet_in_the_speakers_own_voice_is_a_question(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', PAPER_Q)
    assert started(rig, 0), 'the question read off the sheet got no job'
    assert 'страховой риск' in job_input(rig, 0).lower()
    answered(rig, 0, PAPER_A)
    assert rig.said() and rig.said()[0].startswith('Страховой риск')


def test_while_the_hand_writes_in_silence_the_portion_does_not_jump_or_start_again(call):
    rig = call(**LIVE_RULES)
    reads_the_sheet(rig)
    count = len(rig.said())
    rig.pump(5.0)                       # the pen: a portion is written for 6 s at least
    assert len(rig.said()) == count, f'the portion came again over the writing hand: {rig.said()[count:]}'
    assert (rig.c.state() or {}).get('chunk_index') == 0, 'the cursor jumped while the hand wrote'


def test_the_last_words_of_the_portion_open_the_next_one_not_the_first_again(call):
    rig = call(**LIVE_RULES)
    cut = reads_the_sheet(rig)
    rig.pump(2.0)
    last = ' '.join(cut[0].split()[-3:])
    user_turn(rig, 'u2', last)
    assert rig.said()[-1] == cut[1], f'after the last words of the portion the next portion was expected, ECHO said {rig.said()[-1]!r}'
    assert rig.said().count(cut[0]) == 1, 'the first portion was repeated from its start'


def test_the_next_question_read_off_the_sheet_closes_the_old_answer(call):
    rig = call(**LIVE_RULES)
    cut = reads_the_sheet(rig)
    rig.pump(2.0)
    user_turn(rig, 'u2', NEXT_Q)
    assert started(rig, 1), 'the next question of the sheet got no job'
    answered(rig, 1, NEXT_A)
    count = len(rig.said())
    rig.pump(40.0)
    assert rig.said()[count - 1] == NEXT_A
    assert not any(t in cut[1:] for t in rig.said()[count - 1:]), 'a portion of the closed answer came after the next question'
