"""fac-35: 230 «никогда не зелёных» тестов красные в облаке, потому что дерево собирается без данных (cloud_context/bank,
classes/catalog.json, SETTINGS.md); публиковать можно только перечень файлов после проверки приватности, слова владельца
и журналы — никогда; либо обезличенные данные в tests/data; tools/echo_cloud.py.

Приёмка: «публиковать можно только перечень файлов после проверки приватности, слова владельца и журналы — никогда».
Проверка из приёмки: list_source() (реальный шлюз echo_cloud, тот же код, что build() использует для набора файлов)
не должен отдавать ни файла слов владельца (tools/owner_census_owners.json, tools/owner_census_sites.jsonl), ни
журналов (.jsonl, .log) — они никогда не публикуются. Обычные файлы продукта (echo_sync/, tests/, tools/*.py) и
обезличенные данные в tests/data/ — должны проходить (перечень файлов после проверки приватности). keep() (реальный
фильтр пути) обязан вернуть False для слов владельца и журналов — иначе они попадут в перечень.

Тест гонит НАСТОЯЩИЙ list_source и keep из .echo/echo_cloud.py на временном дереве с настоящими файлами (не заглушку),
проверяет ПОВЕДЕНИЕ (какой набор файлов реально возвращается), а не наличие строки кода и не текст исходника.
Красный на текущем коде: keep('tools/owner_census_owners.json') возвращает True и list_source() включает файл слов
владельца в перечень — assert на отсутствие падает. Журналы (.jsonl) keep() тоже пропускает (True).
"""
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.echo'))
sys.path.insert(0, str(ROOT / 'tools'))

import echo_cloud as ec  # noqa: E402  — the real mirror gate: keep()/list_source() decide what the cloud publishes


@pytest.fixture
def source_tree():
    """A temporary product tree with regular files, owner-words files, journals, and a tests/data anonymized file."""
    src = Path(tempfile.mkdtemp(prefix='fac35_src_'))
    (src / 'echo_sync').mkdir()
    (src / 'tests').mkdir()
    (src / 'tests' / 'data').mkdir()
    (src / 'tools').mkdir()
    # regular product files
    (src / 'echo_sync' / 'judge.py').write_text('def is_question(text): return text.endswith("?")')
    (src / 'tests' / 'test_x.py').write_text('def test_answer(): assert 1 == 1')
    (src / 'tools' / 'some_tool.py').write_text('def run(): pass')
    # owner words — must NEVER be published
    (src / 'tools' / 'owner_census_owners.json').write_text('{"owner": "classifier", "title": "Базовый классификатор"}')
    (src / 'tools' / 'owner_census_sites.jsonl').write_text('{"family": "kind", "owner": "classifier"}\n')
    # a journal (.log) — must NEVER be published
    (src / 'tools' / 'build.log').write_text('some log text')
    # anonymized data in tests/data — the allowed alternative
    (src / 'tests' / 'data' / 'bank_portion.json').write_text('{"answer": "how are you"}')
    yield src


def test_keep_rejects_owner_words_and_journals(source_tree):
    """Acceptance: «слова владельца и журналы — никогда». keep() (the real path filter) must return False for the owner
    census files and for journals — otherwise they enter the published file list. RED: keep() currently returns True for
    tools/owner_census_owners.json and tools/owner_census_sites.jsonl and .log files."""
    assert not ec.keep('tools/owner_census_owners.json'), (
        'keep() publishes the owner census (owner words) — the acceptance says owner words are NEVER published'
    )
    assert not ec.keep('tools/owner_census_sites.jsonl'), (
        'keep() publishes the owner census sites journal (owner words) — the acceptance says owner words are NEVER published'
    )
    assert not ec.keep('tools/build.log'), (
        'keep() publishes a .log journal — the acceptance says journals are NEVER published'
    )


def test_list_source_excludes_owner_words_and_journals(source_tree):
    """Acceptance: «публиковать можно только перечень файлов после проверки приватности, слова владельца и журналы — никогда».
    The real list_source() (what build() uses to collect files) must NOT return owner census files or journals — they must
    never enter the published file list. RED: list_source() currently includes tools/owner_census_owners.json."""
    rels = ec.list_source(str(source_tree))
    assert 'tools/owner_census_owners.json' not in rels, (
        f'owner words file is in the published list: {rels}'
    )
    assert 'tools/owner_census_sites.jsonl' not in rels, (
        f'owner journal is in the published list: {rels}'
    )
    assert 'tools/build.log' not in rels, (
        f'log journal is in the published list: {rels}'
    )


def test_list_source_includes_regular_product_files_and_anonymized_data(source_tree):
    """Acceptance: «публиковать можно только перечень файлов после проверки приватности … либо обезличенные данные в tests/data».
    Regular product files (echo_sync/, tests/, tools/*.py) and anonymized data in tests/data/ must be in the published list —
    the file list after the privacy check is what gets published."""
    rels = ec.list_source(str(source_tree))
    assert 'echo_sync/judge.py' in rels, f'regular product file missing from the published list: {rels}'
    assert 'tests/test_x.py' in rels, f'regular test file missing from the published list: {rels}'
    assert 'tools/some_tool.py' in rels, f'regular tool file missing from the published list: {rels}'
    assert 'tests/data/bank_portion.json' in rels, (
        f'anonymized data in tests/data/ must be allowed (the "или обезличенные данные в tests/data" alternative): {rels}'
    )


def test_keep_allows_tests_data_anonymized_files():
    """Acceptance: «либо обезличенные данные в tests/data». keep() must return True for files under tests/data/ — the
    anonymized data path that the acceptance names as the alternative to publishing raw data."""
    assert ec.keep('tests/data/bank_portion.json'), (
        'keep() must allow anonymized data in tests/data/ (the acceptance alternative)'
    )
    assert ec.keep('tests/data/bank/some_bank.json'), (
        'keep() must allow anonymized bank data in tests/data/bank/ (the fac-161 alternative)'
    )
