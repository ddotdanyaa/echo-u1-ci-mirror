"""V4 U140 (U-new-10, P0): the return to the place of a story after a question from the room. Backlog acceptance: a replay: a story, a question, the answer, «дальше» goes on from the next unsaid portion, 10 of 10.

Real ControlledMedia, ShadowEar, NativeMediaSocket (rig ``call``): the story is the answer of the job (four portions, the first said), the question from the room is a second job and its answer, then the owner says «дальше»
in ten forms (ten different stories and questions). Silent repeats are off (``max_auto_repeats`` 0), so only what the owner asked comes. Not run on the laptop. A red test is a defect card for the family K (the judge).
"""
import pytest

from question_kit import LIVE_RULES, answered, call, plan, user_turn      # noqa: F401 - call is the fixture

SCENES = [
    # (the story's question, the story as four portions, the question from the room, its answer, how he goes on)
    ('Расскажи про инерцию', ['Инерция — свойство тела сохранять скорость.', 'Её открыл Галилей.', 'Ньютон записал её первым законом.', 'Без силы скорость не меняется.'],
     'А что такое масса', 'Масса — мера инертности тела.', 'дальше'),
    ('Расскажи про налоги', ['Налоги платят все организации.', 'Главный из них — налог на прибыль.', 'Его ставка двадцать процентов.', 'Платят его каждый квартал.'],
     'А кто проверяет оплату', 'Оплату проверяет налоговая инспекция.', 'давай дальше'),
    ('Расскажи про амортизацию', ['Амортизация переносит стоимость на расходы.', 'Её начисляют каждый месяц.', 'Срок задаёт организация.', 'Метод выбирают в учётной политике.'],
     'А что такое срок полезного использования', 'Это период, в течение которого актив приносит пользу.', 'ладно, дальше'),
    ('Расскажи про фотосинтез', ['Свет попадает на хлорофилл.', 'Вода распадается на кислород и водород.', 'Углекислый газ становится глюкозой.', 'Кислород уходит в воздух.'],
     'А где находится хлорофилл', 'Хлорофилл находится в хлоропластах клеток.', 'так, дальше'),
    ('Расскажи про вклад', ['Вклад — это деньги в банке.', 'Банк платит за них проценты.', 'Проценты бывают простые и сложные.', 'Сложные считают на накопленную сумму.'],
     'А что такое капитализация', 'Капитализация — прибавление процентов к сумме вклада.', 'ну дальше'),
    ('Расскажи про договор', ['Договор фиксирует права сторон.', 'В нём указывают предмет и цену.', 'Важно прописать сроки.', 'Отдельно оговаривают ответственность.'],
     'А что будет, если одна сторона нарушит договор', 'Нарушившая сторона отвечает по условиям договора.', 'и дальше'),
    ('Расскажи про склад', ['Склад хранит товары до продажи.', 'Приход оформляют накладной.', 'Расход оформляют отдельным документом.', 'Раз в год проводят инвентаризацию.'],
     'А как считают остатки', 'Остатки считают по данным учёта и пересчётом.', 'хорошо, поехали дальше'),
    ('Расскажи про отпуск', ['Отпуск положен каждому работнику.', 'Его длительность двадцать восемь дней.', 'Оплачивают его заранее.', 'Часть можно заменить компенсацией.'],
     'А можно ли делить отпуск', 'Можно, одна часть не меньше четырнадцати дней.', 'а теперь дальше'),
    ('Расскажи про вычет', ['Вычет уменьшает налог к уплате.', 'Нужен счёт-фактура.', 'Товар должен быть принят к учёту.', 'Заявить вычет можно три года.'],
     'А что делать, если нет счёта-фактуры', 'Без счёта-фактуры вычет не дадут.', 'дальше пожалуйста'),
    ('Расскажи про аудит', ['Аудит проверяет отчётность.', 'Его проводит независимая фирма.', 'Итог оформляют заключением.', 'Заключение бывает безоговорочным.'],
     'А зачем нужен аудит', 'Аудит повышает доверие к отчётности.', 'ага, дальше'),
]


@pytest.mark.parametrize('story_q,portions,room_q,room_a,go_on', SCENES, ids=[str(n) for n in range(1, 11)])
def test_the_story_goes_on_from_the_next_unsaid_portion_after_a_question_from_the_room(call, story_q, portions, room_q, room_a, go_on):
    rig = call(**LIVE_RULES)
    plan(rig, asked=story_q, answer=' '.join(portions))
    rig.c.max_auto_repeats = 0
    assert rig.said() == [portions[0]], f'precondition: the story began with its first portion: {rig.said()}'
    rig.pump(1.0)
    spoken = len(rig.said())
    user_turn(rig, 'u1', room_q)
    answered(rig, 1, room_a)
    rig.pump(1.5)
    assert len(rig.said()) > spoken and room_a.split()[-1] in rig.said()[-1], f'precondition: the room question was answered: {rig.said()}'
    since = len(rig.said())
    user_turn(rig, 'u2', go_on)
    rig.pump(1.5)
    after = rig.said()[since:]
    assert after == [portions[1]], f'«{go_on}» must go on with the next unsaid portion of the story {portions[1]!r}, said: {after}'
