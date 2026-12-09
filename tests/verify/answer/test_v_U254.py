"""V U254 (backlog 3030): the bank of prepared answers is asked in the owner's own words, not only in the words of the pair.

Owner 09.12 13:57 (OWNER_WORDS.md, 13:57:52): «Вдруг я там вопрос чуть по-другому перестрою… чтобы все адекватно работало»; «даже если я слово говорю какое-то… система все равно из банка подберет».
The stand is the live bank ``history_prepared.json`` (106 pairs, 58 of them about reigns), rebuilt here exactly by its templates, loaded by the product loader the host uses
(controlled_host.py: ``prepared_answers.load``) and asked through ``ControlledMedia._prepared`` like U248. Measured 09.12 14:01 on 302ccead: 374 wordings, 129 right, 245 missed, 0 wrong.
Wanted: figures («Пётр 2»), Roman numerals in any case, another word order, «кто был царём…», no «Россией», a year INSIDE a reign («в 1812 году»), a year of change (both rulers); a neighbour is never taken for the ruler asked.
"""
import pytest

from answer_kit import call                                                             # noqa: F401 - the fixture
from echo_sync.prepared_answers import load

# nominative, genitive, figure, Roman, verb of the reign (the gender), reign, life
RULERS = [
    ('Пётр Второй', 'Петра Второго', '2', 'II', 'правил', (1727, 1730), (1715, 1730)),
    ('Анна Иоанновна', 'Анны Иоанновны', None, None, 'правила', (1730, 1740), (1693, 1740)),
    ('Иван Шестой Антонович', 'Ивана Шестого Антоновича', '6', 'VI', 'правил', (1740, 1741), (1740, 1764)),
    ('Елизавета Петровна', 'Елизаветы Петровны', None, None, 'правила', (1741, 1761), (1709, 1761)),
    ('Пётр Третий', 'Петра Третьего', '3', 'III', 'правил', (1761, 1762), (1728, 1762)),
    ('Екатерина Вторая', 'Екатерины Второй', '2', 'II', 'правила', (1762, 1796), (1729, 1796)),
    ('Павел Первый', 'Павла Первого', '1', 'I', 'правил', (1796, 1801), (1754, 1801)),
    ('Александр Первый', 'Александра Первого', '1', 'I', 'правил', (1801, 1825), (1777, 1825)),
    ('Николай Первый', 'Николая Первого', '1', 'I', 'правил', (1825, 1855), (1796, 1855)),
    ('Александр Второй', 'Александра Второго', '2', 'II', 'правил', (1855, 1881), (1818, 1881)),
    ('Александр Третий', 'Александра Третьего', '3', 'III', 'правил', (1881, 1894), (1845, 1894)),
    ('Николай Второй', 'Николая Второго', '2', 'II', 'правил', (1894, 1917), (1868, 1918)),
]


def _span(years):
    return f'С {years[0]} по {years[1]} год.'


def _bank():
    pairs = []
    for nom, gen, figure, roman, verb, reign, life in RULERS:
        lived = 'жила' if verb == 'правила' else 'жил'
        pairs += [(f'В какие годы {verb} {nom}?', _span(reign)), (f'Когда {verb} {nom}?', _span(reign)), (f'Назови годы правления {gen}.', _span(reign))]
        if roman:
            pairs.append((f'В какие годы {verb} {nom.replace(" Шестой", " VI") if figure == "6" else nom.split()[0] + " " + roman}?', _span(reign)))
        pairs.append((f'Кто правил Россией с {reign[0]}-го по {reign[1]}-й год?', nom + '.'))
        pairs += [(f'В какие годы {lived} {nom}?', _span(life)), (f'Назови годы жизни {gen}.', _span(life))]
    pairs += [(f'Годы правления {gen}?', _span(reign)) for _, gen, _, _, _, reign, _ in RULERS]
    pairs += [(f'Годы жизни {gen}?', _span(life)) for _, gen, _, _, _, _, life in RULERS]
    return pairs


@pytest.fixture
def bank(call, tmp_path):
    pairs = _bank()
    assert len(pairs) == 106
    path = tmp_path / 'history_prepared.txt'
    path.write_text(''.join(f'В: {q}\nО: {a}\n\n' for q, a in pairs), encoding='utf-8')
    rig = call()
    rig.c.prepared = load(str(path))                                                    # as controlled_host.py does for the live profile
    return rig.c._prepared


def _wordings():
    """(question, wanted answer): the wordings the owner may use for each ruler; every one must give the pair of THIS ruler."""
    cases = []
    for nom, gen, figure, roman, verb, reign, life in RULERS:
        name, name_gen = nom, gen
        lived = 'жила' if verb == 'правила' else 'жил'
        cases += [(f'Подскажи пожалуйста когда {verb} {name}', _span(reign)), (f'{name} когда {verb}', _span(reign)),
                  (f'Годы правления {name_gen} назови', _span(reign)), (f'Скажи годы правления {name_gen}', _span(reign)),
                  (f'В какие годы {lived} {name}', _span(life)), (f'Годы жизни {name_gen} назови', _span(life)),
                  (f'Кто был царём с {reign[0]} по {reign[1]}', nom + '.'), (f'Кто правил с {reign[0]} по {reign[1]} год', nom + '.'),
                  (f'Кто правил Россией с {reign[0]} по {reign[1]}', nom + '.')]
        if figure:
            first = name.split()[0]
            first_gen = name_gen.split()[0]
            cases += [(f'Когда {verb} {first} {figure}', _span(reign)),
                      (f'Годы правления {first_gen} {roman}', _span(reign)), (f'Назови годы правления {first_gen} {figure}', _span(reign)),
                      (f'В какие годы {lived} {first} {roman}', _span(life)), (f'Годы жизни {first_gen} {figure}', _span(life))]
    return cases


def test_the_wordings_of_the_owner_find_the_pair_of_that_ruler(bank):
    wrong = [(q, want, got) for q, want in _wordings() if (got := bank(q)) != want]
    assert not wrong, f'U254: {len(wrong)} of {len(_wordings())} wordings missed or wrong, first: {wrong[:6]}'


@pytest.mark.parametrize('question, wanted', [
    ('Кто правил в 1812 году', 'Александр Первый.'), ('Кто был царём в 1812 году', 'Александр Первый.'), ('Кто правил Россией в 1812', 'Александр Первый.'),
    ('Кто правил в 1900 году', 'Николай Второй.'), ('Кто был императором в 1870 году', 'Александр Второй.'), ('Кто правил в 1735 году', 'Анна Иоанновна.'),
])
def test_a_year_inside_a_reign_gives_its_ruler(bank, question, wanted):
    assert bank(question) == wanted, f'U254: {question!r} -> {bank(question)!r}'


@pytest.mark.parametrize('question, wanted', [
    ('Кто правил в 1762 году', 'Пётр Третий и Екатерина Вторая.'), ('Кто был царём в 1796 году', 'Екатерина Вторая и Павел Первый.'),
    ('Кто правил Россией в 1801 году', 'Павел Первый и Александр Первый.'), ('Кто правил в 1741 году', 'Иван Шестой Антонович и Елизавета Петровна.'),
])
def test_the_year_of_a_change_gives_both_rulers(bank, question, wanted):
    assert bank(question) == wanted, f'U254: {question!r} -> {bank(question)!r}'


@pytest.mark.parametrize('question', [
    'Когда правил Пётр Первый', 'Когда правил Александр 4', 'Когда правил Пётр', 'Когда правил Николай Третий', 'Кто правил в 1500 году', 'Кто правил в 1920 году',
    'Когда родился Пётр Второй', 'Когда умер Николай Второй', 'Сколько будет два плюс два', 'Какая столица у Франции', 'Кто правил Францией с 1796 по 1801',
    'Когда правил Пётр Третий и Екатерина Вторая вместе', 'Годы правления Анны Леопольдовны', 'В какие годы жил Пушкин',
])
def test_a_neighbour_or_a_question_not_of_the_bank_gets_no_answer(bank, question):
    assert bank(question) is None, f'U254: {question!r} must not be answered from the bank, got {bank(question)!r}'


def test_the_words_of_the_pair_still_work(bank):
    wrong = [(q, a, bank(q)) for q, a in _bank() if bank(q) != a]
    assert not wrong, f'U254: the pairs of the bank themselves: {wrong[:5]}'
