"""V U248 (backlog 3024): Prepared answers for rulers."""
from answer_kit import call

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
    
    # Passing the file path to call fixture, expecting the controller to load it
    rig = call(prepared_answers_file=str(pairs_file))
    
    for question, expected_answer in PAIRS:
        found = rig.c._prepared(question)
        assert found == expected_answer, f"U248: Expected '{expected_answer}', but got '{found}' for question '{question}'"
