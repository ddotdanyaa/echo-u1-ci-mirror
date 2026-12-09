import pytest
from echo_sync.prepared_answers import PreparedAnswers
from test_h3_tempo import call

FRIEND_QUESTIONS = [
    ('Кто твой лучший друг', 'Мой лучший друг — это ты.'),
    ('Что любит твой друг', 'Он любит долгие прогулки.'),
    ('Где живёт твой друг', 'Он живёт в Москве.'),
    ('Сколько лет твоему другу', 'Ему двадцать пять лет.'),
    ('Как зовут твоего друга', 'Его зовут Саша.'),
    ('Что вы делаете вместе', 'Мы вместе читаем книги.'),
    ('Почему ты дружишь с ним', 'Он всегда помогает мне.'),
    ('Когда вы познакомились', 'Мы познакомились в школе.'),
    ('Какой у него характер', 'Он добрый и весёлый.'),
    ('Что делает твой друг по вечерам', 'По вечерам он играет на гитаре.'),
]

def test_answers_to_the_friends_questions_are_in_the_bank_and_found_by_search(call, tmp_path):
    pairs_file = tmp_path / 'friend_pairs.txt'
    with open(pairs_file, 'w', encoding='utf-8') as fh:
        for q, a in FRIEND_QUESTIONS:
            fh.write(f'В: {q}\nО: {a}\n\n')
    
    # Rig provides a controller via call fixture; we pass the file to settings
    rig = call(prepared_answers_file=str(pairs_file))
    
    # The requirement is that rig.c.prepared is loaded
    assert rig.c.prepared is not None, 'U114: the bank is not loaded on the controller'
    
    for question, answer in FRIEND_QUESTIONS:
        found = rig.c.prepared.lookup(question)
        assert found == answer, f'U114: question "{question}" did not return expected answer "{answer}", got "{found}"'

