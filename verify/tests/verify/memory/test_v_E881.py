import re
from memory_kit import M, request_asking, say_raw

QUIZ_A = 'Вопрос викторины: какая столица Франции? Вариант А Лондон. Вариант Б Париж. Вариант В Берлин.'
QUIZ_B = 'Следующий вопрос викторины: какая столица Германии? Вариант А Мюнхен. Вариант Б Берлин. Вариант В Гамбург.'

def mind(request):
    if M.asked(request).strip() != 'А?':
        return '—'
    found = re.findall(r'Вариант А ([А-Яа-я]+)', M.whole(request))
    if not found:
        return M.UNKNOWN
    return f'Вариант А — {found[-1]}.'

def play(tmp_path, quizzes):
    call = M.Call(tmp_path, mind=mind)
    try:
        for quiz in quizzes:
            call.say(quiz)
            call.pump(1.0, 1.0)
            for _ in range(20):
                call.chatter()
                call.pump(1.0, 1.0)
        say_raw(call, 'А?', 'ua')
        # Give it some time to process the request
        call.pump(2.0, 1.0)
        return request_asking(call, 'А?'), call.cues(), call.requests
    finally:
        call.close()

def test_after_20_replies_and_a_quiz_a_question_gets_the_right_answer(tmp_path):
    request, cues, requests = play(tmp_path, [QUIZ_A])
    if request is None:
        print("\nRequests found:")
        for n, m, r in requests:
            print(f"Minute {m}: {M.asked(r)}")
    assert request is not None, f'no request was made for «А?» (requests: {len(requests)})'
    assert 'Вариант А Лондон' in M.whole(request), f'the quiz is not in the request of «А?» after 20 replies: {M.memory_of(request)[:500]!r}'
    assert 'Вариант А — Лондон.' in cues, f'«А?» did not get the right answer: {cues}'

def test_after_a_change_of_topic_the_answer_does_not_mix_in_the_old_question(tmp_path):
    request, cues, requests = play(tmp_path, [QUIZ_A, QUIZ_B])
    assert request is not None, f'no request was made for «А?» (requests: {len(requests)})'
    assert 'Вариант А — Мюнхен.' in cues, f'«А?» did not get the right answer for the new quiz: {cues}'
    assert 'Вариант А — Лондон.' not in cues, f'the answer mixes in the old quiz: {cues}'
