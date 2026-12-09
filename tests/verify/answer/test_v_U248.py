"""V U248 (backlog 3024): Prepared answers for rulers.

The stand call() does not run the host, so the bank is loaded by the product loader the host uses
(controlled_host.py:340-342; the same rig pattern as tests/test_w2_prepared.py:173). Coordinator 09.12: the old form
call(prepared_answers_file=...) never reached the controller in the stand, so the test asked for a second loading path.
"""
from answer_kit import call
from echo_sync.prepared_answers import load
from echo_sync.settings import resolve

PAIRS = [
    ("В какие годы правил Николай Второй?", "С 1894 по 1917 год."),
    ("Назови годы жизни Николая Второго", "С 1868 по 1918 год."),
    ("Кто правил Россией с 1741-го по 1761-й год?", "Елизавета Петровна."),
]

def test_prepared_answers_for_rulers_acceptance(call, tmp_path):
    pairs_file = tmp_path / 'rulers.txt'
    with open(pairs_file, 'w', encoding='utf-8') as f:
        for q, a in PAIRS:
            f.write(f"В: {q}\nО: {a}\n\n")
    
    assert resolve({'prepared_answers_file': str(pairs_file)})['prepared_answers_file'] == str(pairs_file)   # the profile key reaches the host
    rig = call()
    rig.c.prepared = load(str(pairs_file))   # as controlled_host.py:340-342 does for the live profile
    
    for question, expected_answer in PAIRS:
        found = rig.c._prepared(question)
        assert found == expected_answer, f"U248: Expected '{expected_answer}', but got '{found}' for question '{question}'"
