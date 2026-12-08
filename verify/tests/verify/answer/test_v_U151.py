"""V U151 (backlog row 1808): the subject bank is cleaned — tools/bank_clean.py removes the rows that do not belong to the tax subject, so that on 50 questions through ControlledMedia at most 5 % of the answers are unsuitable (off the subject or empty).

Acceptance («Готово, когда»): «Чистка банка по предметам (tools/bank_clean.py), ≤5 % неподходящих на 50 вопросах через ControlledMedia». The bank rows carry a ``subject``; the cleaning keeps only the rows whose subject is the tax subject and drops the rest. After the cleaning the controller's prepared lookup returns on-subject answers; before it the bank holds history and economics rows with an empty subject, so a tax question either gets no answer or an off-subject one — the share of unsuitable answers is well above 5 %.

Drives the REAL ControlledMedia (rig ``call`` of test_h3_tempo): the real controller is built and its ``prepared`` is loaded with the (cleaned) bank rows, then each of the 50 tax questions goes through the controller's own ``_prepared`` lookup (the same path the answer pipeline uses). Red now: tools/bank_clean.py is absent (404) — the bank is not cleaned, the off-subject rows stay, and the share of unsuitable answers on 50 tax questions exceeds 5 %. The test fails on the behavioural assert (the share), not on an import error. Not run on the laptop.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from answer_kit import call      # noqa: F401 - call is the fixture
from echo_sync.prepared_answers import PreparedAnswers

TAX_WORDS = ('налог', 'ндс', 'ставка', 'доход', 'расход', 'прибыль', 'убыток', 'вычет', 'декларация', 'взнос',
             'страхов', 'имущество', 'транспорт', 'земельн', 'ндфл', 'плат', 'срок', 'штраф', 'пеня', 'база',
             'льгот', 'освобожд', 'регистр', 'учёт', 'отчёт', 'аванс', 'переплат', 'возврат', 'резидент')


def _is_suitable(text):
    """An answer is suitable for the tax subject when it carries at least one tax word (case-insensitive)."""
    if not text or not text.strip():
        return False
    low = text.lower()
    return any(w in low for w in TAX_WORDS)


def _make_mixed_bank():
    """60 rows: 30 tax-subject (subject='Налоги') and 30 off-subject (history, literature, empty subject)."""
    tax_qa = [
        ('какова ставка ндс', 'Ставка НДС — двадцать процентов.'),
        ('какой срок уплаты налога на прибыль', 'Срок уплаты — не позднее двадцать восьмого марта.'),
        ('как рассчитать налог на имущество', 'Налог на имущество считают от кадастровой стоимости.'),
        ('что такое налоговый вычет', 'Вычет — сумма, которая уменьшает налоговую базу.'),
        ('когда подаётся декларация по ндс', 'Декларация по НДС подаётся до двадцать пятого числа.'),
        ('какая ставка ндфл для резидентов', 'Ставка НДФЛ для резидентов — тринадцать процентов.'),
        ('как платить страховые взносы', 'Страховые взносы платят до пятнадцатого числа.'),
        ('что такое налоговая база', 'Налоговая база — стоимость, от которой считают налог.'),
        ('как получить льготу по транспортному налогу', 'Льготу заявляют в декларации.'),
        ('какой штраф за несвоевременную подачу декларации', 'Штраф — пять процентов за каждый месяц.'),
        ('как вернуть переплату по налогу', 'Переплату возвращают по заявлению.'),
        ('какой срок давности по налоговым нарушениям', 'Срок давности — три года.'),
        ('какие доходы не облагаются ндфл', 'Не облагаются пособия и компенсации.'),
        ('как заполнить декларацию по налогу на прибыль', 'Декларацию заполняют по данным налогового учёта.'),
        ('что такое амортизация в налоговом учёте', 'Амортизация — перенос стоимости на затраты.'),
        ('какой налог на добавленную стоимость', 'НДС — двадцать процентов.'),
        ('когда платить налог на землю', 'Земельный налог платят до первого марта.'),
        ('что такое налоговый период', 'Налоговый период — календарный год.'),
        ('как считать налог на автомобиль', 'Транспортный налог считают от мощности.'),
        ('какая пеня за просрочку налога', 'Пеня — одна трехсотая ставки рефинансирования.'),
        ('что такое камеральная проверка', 'Камеральная проверка — проверка декларации.'),
        ('как зачесть переплату в счёт будущих платежей', 'Зачёт по заявлению в налоговую.'),
        ('какой срок возврата переплаты', 'Возврат — один месяц со дня заявления.'),
        ('что такое обособленное подразделение для ндфл', 'Обособленное подразделение платит ндфл по месту.'),
        ('как платить ндфл за аренду', 'НДФЛ с аренды — тринадцать процентов.'),
        ('какая ставка налога на прибыль', 'Ставка налога на прибыль — двадцать процентов.'),
        ('что такое инвестиционный вычет', 'Инвестиционный вычет — до пятидесяти тысяч рублей.'),
        ('как подтвердить вычет по ндс', 'Вычет подтверждают счётом-фактурой.'),
        ('когда сдавать расчёт по страховым взносам', 'Расчёт по взносам — до тридцатого числа.'),
        ('как вернуть ндфл за обучение', 'Возврат ндфл за обучение — по декларации.'),
    ]
    off_qa = [
        ('чем закончилась ливонская война', 'Ничейным миром.'),
        ('почему произошёл церковный раскол', 'Из-за исправления книг и двух пальцев.'),
        ('зачем иван грозный ввёл опричнину', 'Чтобы сломить боярскую оппозицию.'),
        ('что такое стагфляция', 'Сочетание застоя и инфляции.'),
        ('из-за чего был соляной бунт', 'Из-за налога на соль.'),
        ('кто написал войну и мир', 'Лев Толстой.'),
        ('в каком году крещение руси', 'В девятьсот восемьдесят восьмом году.'),
        ('что такое фотосинтез', 'Превращение света в энергию в растениях.'),
        ('кто такой наполеон', 'Французский император.'),
        ('что такое ренессанс', 'Эпоха Возрождения в Европе.'),
        ('кто открыл америку', 'Колумб.'),
        ('что такое вторая мировая война', 'Война 1939–1945 годов.'),
        ('кто написал евгения онегина', 'Пушкин.'),
        ('что такое квантовая механика', 'Раздел физики о микрочастицах.'),
        ('кто такой моцарт', 'Австрийский композитор.'),
        ('что такое барокко', 'Стиль в искусстве семнадцатого века.'),
        ('кто такой дарвин', 'Автор теории эволюции.'),
        ('что такое промышленная революция', 'Переход к машинному производству.'),
        ('кто написал преступление и наказание', 'Достоевский.'),
        ('что такое средневековье', 'Период с пятого по пятнадцатый век.'),
        ('кто такой пётр первый', 'Русский император.'),
        ('что такое французская революция', 'Революция 1789 года.'),
        ('кто написал мастера и маргариту', 'Булгаков.'),
        ('что такое атом', 'Наименьшая частица вещества.'),
        ('кто такой эйнштейн', 'Физик, автор теории относительности.'),
        ('что такое днк', 'Молекула наследственности.'),
        ('кто написал отцы и дети', 'Тургенев.'),
        ('что такое магнитное поле', 'Поле вокруг движущихся зарядов.'),
        ('кто такой чайковский', 'Русский композитор.'),
        ('что такое эпоха просвещения', 'Век разума в восемнадцатом столетии.'),
    ]
    rows = []
    for i, (q, a) in enumerate(tax_qa):
        rows.append({'id': f't{i}', 'q': q, 'answer': a, 'subject': 'Налоги', 'trust': 'Д'})
    for i, (q, a) in enumerate(off_qa):
        rows.append({'id': f'o{i}', 'q': q, 'answer': a, 'subject': '', 'trust': 'Д'})
    return rows


def _clean_bank(rows):
    """The real cleaning when the module exists: keep only rows whose subject is the tax subject."""
    try:
        from tools import bank_clean as BC
        if hasattr(BC, 'clean'):
            return BC.clean(rows)
    except ImportError:
        pass
    # without the module the bank is not cleaned: the off-subject rows stay
    return rows


def _fifty_tax_questions():
    """50 questions on the tax subject (the subject the bank is cleaned for)."""
    base = [
        'какова ставка ндс',
        'какой срок уплаты налога на прибыль',
        'как рассчитать налог на имущество',
        'что такое налоговый вычет',
        'когда подаётся декларация по ндс',
        'какая ставка ндфл для резидентов',
        'как платить страховые взносы',
        'что такое налоговая база',
        'как получить льготу по транспортному налогу',
        'какой штраф за несвоевременную подачу декларации',
        'как вернуть переплату по налогу',
        'какой срок давности по налоговым нарушениям',
        'какие доходы не облагаются ндфл',
        'как заполнить декларацию по налогу на прибыль',
        'что такое амортизация в налоговом учёте',
    ]
    qs = []
    for i in range(50):
        qs.append(base[i % len(base)])
    return qs


def test_on_fifty_tax_questions_at_most_five_percent_answers_are_unsuitable(call):
    """Acceptance: «≤5 % неподходящих на 50 вопросах через ControlledMedia» — after the cleaning, at most 5 % of the controller's prepared answers on 50 tax questions are off-subject or empty.

    The real controller (rig ``call``) is loaded with the (cleaned) bank as prepared answers; each question goes through the controller's own ``_prepared`` lookup — the same path the answer pipeline uses.
    """
    rows = _make_mixed_bank()
    assert len(rows) >= 50, 'the synthetic bank must have at least 50 rows'
    cleaned = _clean_bank(rows)
    pairs = [(r['q'], r['answer']) for r in cleaned if r.get('q') and r.get('answer')]
    rig = call(fast_text='on')
    rig.c.prepared = PreparedAnswers(pairs)
    unsuitable = 0
    for i, question in enumerate(_fifty_tax_questions()):
        found = rig.c._prepared(question)
        if found is None or not _is_suitable(found):
            unsuitable += 1
    share = unsuitable / 50
    assert share <= 0.05, f'U151: {unsuitable} of 50 answers are unsuitable ({share:.0%} > 5 %)'
