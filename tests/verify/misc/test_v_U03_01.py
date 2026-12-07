"""V U03-01 (the part that is code): dates that the voice reads. Text is brought to words before it reaches SAPI (``controlled_host.spoken_form``); a set of dates is checked as a class, not one phrase.

Found on claude/one by a probe of ``speech_text.speak``: a range written with the words «с … по …» / «от … до …» reads its first day as a cardinal in the genitive («с 1 по 5 мая» -> «с одного по пятое мая»), the day has to be an ordinal: «с первого по пятое мая». The dashed form («1–5 мая») and single dates are right already and are held by the controls. The accent in words with two stresses (замок) is heard by an ear only: it stays on the row as ТЕЛЕФОН.
Drives the real ``spoken_form`` (the text of a cue before the voice). Not run on the laptop.
"""
import pytest

from echo_sync.controlled_host import spoken_form

RANGES = [
    ('с 1 по 5 мая', 'с первого по пятое мая'),
    ('с 10 по 20 июня', 'с десятого по двадцатое июня'),
    ('от 1 до 3 января', 'от первого до третьего января'),
    ('С 21 по 23 марта', 'С двадцать первого по двадцать третье марта'),
    ('с 1 по 5 мая 2027 года', 'с первого по пятое мая две тысячи двадцать седьмого года'),
]

HELD = [
    ('1–3 мая', 'с первого по третье мая'),
    ('с 5 мая по 7 июня', 'с пятого мая по седьмое июня'),
    ('до 1 сентября', 'до первого сентября'),
    ('в период с 1 апреля по 30 июня', 'в период с первого апреля по тридцатое июня'),
    ('7 ноября 2026 года', 'седьмого ноября две тысячи двадцать шестого года'),
    ('до 31.12.2026', 'до тридцать первого декабря две тысячи двадцать шестого года'),
]


@pytest.mark.parametrize('text, spoken', RANGES, ids=[r[0] for r in RANGES])
def test_a_range_of_days_with_the_words_from_to_reads_its_first_day_as_an_ordinal(text, spoken):
    assert spoken_form(text) == spoken, spoken_form(text)


@pytest.mark.parametrize('text, spoken', HELD, ids=[r[0] for r in HELD])
def test_the_dates_that_are_read_right_stay_right(text, spoken):
    assert spoken_form(text) == spoken, spoken_form(text)
