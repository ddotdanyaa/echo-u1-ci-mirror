"""V4 U114 (P1): ответы на вопросы друга лежат в банке и находятся поиском. Карточка: «ответы на вопросы друга в банк; тест через ControlledMedia на 10 вопросах, ответ находится поиском».

Реальный ControlledMedia (rig ``call``): файл с десятью парами вопрос-ответ о друге передаётся профилем (``prepared_answers_file``); контроллер должен загрузить банк и находить каждый ответ поиском (``_prepared``). На текущем коде rig не читает ``prepared_answers_file`` — ``rig.c.prepared`` пуст, ответ не находится. Красный тест — карточка дефекта для семьи A (answer)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'portion'))

from answer_kit import call          # noqa: F401 - call is the fixture
from echo_sync.prepared_answers import PreparedAnswers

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
    pairs_file = str(tmp_path / 'friend_pairs.txt')
    with open(pairs_file, 'w', encoding='utf-8') as fh:
        for q, a in FRIEND_QUESTIONS:
            fh.write(f'В: {q}\nО: {a}\n\n')
    rig = call(prepared_answers_file=pairs_file)
    assert rig.c.prepared is not None, 'U114: the bank is not loaded on the controller'
    missing = []
    for question, answer in FRIEND_QUESTIONS:
        found = rig.c._prepared(question)
        if found != answer:
            missing.append((question, found))
    assert not missing, f'U114: the bank did not find the answer by search for {len(missing)} of 10 questions: {missing[:3]}'
