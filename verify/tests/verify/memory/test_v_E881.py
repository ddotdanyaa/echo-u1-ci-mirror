"""V4 E881 (owner 26.11 ~09:30): the map of the conversation in the memory: the last 15 replies whole, the rest of the last hour in brief; the question and the options of a quiz stay available until the next question.
Backlog acceptance: after 20 replies and a quiz the question «А?» gets the right answer; after a change of topic the answer does not mix in the old question. ``ConversationMemory`` is wired into ``cm_answer`` /
ControlledMedia; the dead ``instant.handle_input`` is deleted.

Real ControlledMedia through ``helpers_night_memory.Call``: the quiz is said in the room, 20 other replies follow, then «А?» (the cloud's own turn). The text model answers from the request alone. Not run on the laptop.
A red test is a defect card for the memory (v6_memory / cm_answer).
"""
import re

from memory_kit import M, request_asking, say_raw

QUIZ_A = 'Вопрос викторины: какая столица Франции? Вариант А Лондон. Вариант Б Париж. Вариант В Берлин.'
QUIZ_B = 'Следующий вопрос викторины: какая столица Германии? Вариант А Мюнхен. Вариант Б Берлин. Вариант В Гамбург.'


def mind(request):
    if M.asked(request).strip() != 'А?':
        return '—'
    found = re.findall(r'Вариант А ([А-Яа-я]+)', M.whole(request))
    return ('Вариант А — %s.' % '; '.join(dict.fromkeys(found))) if found else M.UNKNOWN


def play(tmp_path, quizzes):
    call = M.Call(tmp_path, mind=mind)
    try:
        call.go(1.0)
        for quiz in quizzes:
            call.say(quiz)
            call.pump(10.0, 1.0)
            for _ in range(20):
                call.chatter()
                call.pump(12.0, 1.0)
        say_raw(call, 'А?', 'ua')
        return request_asking(call, 'А?'), call.cues(), [M.asked(r) for n, _, r in call.requests][-3:]
    finally:
        call.close()


def test_after_20_replies_and_a_quiz_a_question_gets_the_right_answer(tmp_path):
    request, cues, tail = play(tmp_path, [QUIZ_A])
    assert request is not None, f'no request was made for «А?» (the last asked: {tail})'
    assert 'Вариант А Лондон' in M.whole(request), f'the quiz is not in the request of «А?» after 20 replies: {M.memory_of(request)[:500]!r}'
    assert 'Вариант А — Лондон.' in cues, f'«А?» did not get the right answer: {cues[-3:]}'


def test_after_a_change_of_topic_the_answer_does_not_mix_in_the_old_question(tmp_path):
    request, cues, tail = play(tmp_path, [QUIZ_A, QUIZ_B])
    assert request is not None, f'no request was made for «А?» (the last asked: {tail})'
    answer = [c for c in cues if c.startswith('Вариант А')][-1:] or ['']
    assert answer[0] == 'Вариант А — Мюнхен.', f'the answer is not the new question\'s alone (old options mixed in or lost): {answer[0]!r}'


def test_the_dead_instant_handle_input_is_deleted():
    from echo_sync import instant
    assert not hasattr(instant, 'handle_input'), 'the dead instant.handle_input (PR #152) is still there'


def test_the_conversation_memory_is_wired_into_the_answer_path():
    import echo_sync.conversation_memory as cmem
    from pathlib import Path
    root = Path(cmem.__file__).parent
    users = [p.name for p in root.glob('*.py') if p.name != 'conversation_memory.py' and 'ConversationMemory' in p.read_text(encoding='utf-8')]
    assert users, 'ConversationMemory is called from nowhere (no module of echo_sync uses it)'
