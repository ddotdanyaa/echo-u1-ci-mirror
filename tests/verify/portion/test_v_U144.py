"""V4 U144 (OWNER_REQUIREMENTS_20261114 U-new-14, P0): the rule of the length of a portion, 1-8 words by syllables and by sense; portions of two words must not be, except the tail of an answer.
Backlog acceptance: replay through ControlledMedia: the share of portions of <=2 words is <=5 %.

Real ControlledMedia built as the host builds it (``helpers_s6_ack.Dictation`` with the settings the host gives a call), a corpus of answers of the spoken kind (short sentences among long ones). What is read
is the plan the controller cut (``state()['chunks']``). The pause between portions in the passport is a measurement of a call, not here. Not run on the laptop. A red test is a defect card for the portioner.
"""
import pytest

from portion_kit import H

ANSWERS = [
    'Амортизация — это постепенный перенос стоимости основного средства на расходы. Это нужно для учёта. Начисляют её каждый месяц, начиная со следующего за вводом в эксплуатацию. Срок полезного использования задаёт организация.',
    'Срок уплаты налога наступает через десять дней после отчётного периода. Ставка налога составляет двадцать процентов. Платёж вносится в бюджет. Копию платёжки лучше сохранить.',
    'Купили материалы за десять тысяч рублей. Дебет счёта материалов, кредит счёта расчётов с поставщиками. Да. Затем оплата поставщику закрывает долг по счёту.',
    'Налоговый вычет можно получить, если есть счёт-фактура и товар принят к учёту. Это важно. Заявить вычет нужно в течение трёх лет с момента принятия товара на учёт.',
    'Инерция — свойство тела сохранять состояние покоя или равномерного движения. Так сказал Ньютон. Пока на тело не подействует внешняя сила, оно ничего не меняет в своём движении.',
    'Гарантия на оборудование составляет двадцать четыре месяца с даты поставки. Она покрывает замену любых узлов. Расходные материалы не входят в гарантию. Звоните нам.',
    'Для начала нужно собрать документы: паспорт, выписку из реестра и доверенность. Потом подаём заявление. Ответ приходит в течение пяти рабочих дней, если нет замечаний.',
    'Проценты по вкладу простые. Сто тысяч рублей на два года под двадцать процентов годовых дают сорок тысяч рублей дохода. Итого на счёте будет сто сорок тысяч. Всё просто.',
]


def portions_of(tmp_path, answer, n):
    d = H.Dictation(tmp_path / ('d%d' % n), answer, settings=H.PROD_SETTINGS)
    return [str(x) for x in d.chunks]


def words(portion):
    return [w for w in portion.replace('—', ' ').split() if any(ch.isalnum() for ch in w)]


def test_the_share_of_portions_of_two_words_or_less_is_at_most_five_percent_the_tail_apart(tmp_path):
    body, short = 0, []
    for n, answer in enumerate(ANSWERS):
        chunks = portions_of(tmp_path, answer, n)
        assert len(chunks) >= 3, f'precondition: the answer was cut into portions: {chunks}'
        for portion in chunks[:-1]:                      # the tail is the one exception of the rule
            body += 1
            if len(words(portion)) <= 2:
                short.append(portion)
    assert body >= 20, 'precondition: enough portions to count a share'
    assert len(short) / body <= 0.05, f'{len(short)} of {body} portions are of 2 words or less (rule: <=5 %): {short}'


def test_no_portion_is_longer_than_eight_words(tmp_path):
    long = []
    for n, answer in enumerate(ANSWERS):
        long += [p for p in portions_of(tmp_path, answer, 100 + n) if len(words(p)) > 8]
    assert not long, f'portions of more than 8 words: {long}'


def test_the_cut_loses_no_word_of_the_answer(tmp_path):
    for n, answer in enumerate(ANSWERS):
        chunks = portions_of(tmp_path, answer, 200 + n)
        assert [w.lower() for w in words(' '.join(chunks))] == [w.lower() for w in words(answer)], chunks
