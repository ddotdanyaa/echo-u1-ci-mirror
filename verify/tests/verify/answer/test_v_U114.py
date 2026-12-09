import pytest
from echo_sync.controlled_media import ControlledMedia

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

def test_answers_to_the_friends_questions_are_in_the_bank_and_found_by_search():
    cm = ControlledMedia()
    # On current code, ControlledMedia does not load friend questions automatically,
    # so cm.prepared should be None or lookup should fail/return None.
    for question, expected in FRIEND_QUESTIONS:
        found = cm.prepared.lookup(question) if cm.prepared else None
        assert found == expected, f'U114: expected "{expected}", got "{found}"'
