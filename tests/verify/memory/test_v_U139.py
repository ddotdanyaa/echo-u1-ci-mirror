"""V4 U139 (U-new-9, P0): the memory of a day and further: a search by SENSE, not by a keyword. Backlog acceptance: a question tied by sense to a session of the day before, with no word in common, finds it.

Real ControlledMedia through ``helpers_night_memory.Call`` (the ledger on the disk tier of the stand's directory): a fact said in a call, the line drops, the phone dials again 26 hours later (a new call over the same state), the
question has NO word of the fact, and two unrelated replies follow the fact in the same call (so the latest earlier reply is NOT the fact: a pick by recency alone fails). The text model answers from the request alone. The load limit of U71 is a measurement and is not read here. Not run on the laptop. A red test is a defect card for the memory (cm_memory / v6_memory).
"""
from memory_kit import M, say_raw

FACT = 'Грузчики приедут в среду к девяти утра.'
QUESTION = 'Кто и когда заберёт коробки со склада?'
OTHER = 'Какой сегодня курс доллара?'
AFTER = ['Отчёт по продажам сдадим в пятницу.', 'Завтра обещают сильный дождь.']     # said after the fact in the same call


def mind(request):
    q, seen = M.asked(request), M.whole(request)
    if q.strip() == QUESTION:
        return 'Грузчики приедут в среду к девяти утра.' if 'Грузчики приедут в среду' in seen else M.UNKNOWN
    return '—'


def test_a_question_with_no_word_of_the_session_of_the_day_before_finds_it(tmp_path):
    assert not (set(w.strip('.,?').lower() for w in FACT.split()) & set(w.strip('.,?').lower() for w in QUESTION.split()) - {'и', 'в', 'к'}), 'precondition: no word in common'
    assert not any(set(w.strip('.,?').lower() for w in line.split()) & set(w.strip('.,?').lower() for w in QUESTION.split()) - {'и', 'в', 'к'} for line in AFTER), 'precondition: the replies after the fact share no word with the question'
    call = M.Call(tmp_path, mind=mind, conversation_ledger='disk')
    try:
        call.go(1.0)
        call.say(FACT)
        call.pump(5.0, 1.0)
        for line in AFTER:
            call.say(line)
            call.pump(5.0, 1.0)
        call.jobs_done()
        day_files = [f for f in tmp_path.rglob('*') if f.is_file() and f.suffix in ('.jsonl', '.log', '.txt') and 'Грузчики' in f.read_text(encoding='utf-8', errors='replace')]
        assert day_files, 'precondition: the fact is on the disk tier of the ledger'
        call.w.clock.t += 26 * 3600.0                 # the day after
        call.redial(0.0)
        call.go(0.5)
        call.ask(QUESTION)
        request = call.request_for(QUESTION)
        cues = call.cues()
    finally:
        call.close()
    assert 'Грузчики приедут в среду' in M.whole(request), f'the session of the day before is not in the request of a question tied to it by sense: {M.memory_of(request)[:400]!r}'
    assert any('в среду' in cue for cue in cues), f'the prompt did not use it: {cues[-3:]}'
