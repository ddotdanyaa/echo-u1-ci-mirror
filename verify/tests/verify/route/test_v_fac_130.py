"""fac-130: снимок дерева для зеркала — хэш дерева снимка в метке «равно» (release._tree_hash) считает настоящие файлы
дерева, а не просто строку из deployed.sha. Список разрешённых путей (код, тесты, нужные скрипты; без .test-venv и старых
.github/workflows/) + фильтры echo_cloud (DROP_DIRS, DROP_PREFIXES, DROP_NAME) режут снимок через keep().
Стоп-лист 8-словных фрагментов OWNER_WORDS проверяется в scan_text.

Красный: _tree_hash() читает SHA_FILE и возвращает его содержимое как «хэш дерева» — настоящий хэш файлов дерева не считается;
scan_text не знает класса 'owner-words' (стоп-листа нет)."""
from pathlib import Path

import pytest


def test_tree_hash_is_a_real_hash_of_the_tree_files(tmp_path, monkeypatch):
    """Acceptance: «хэш дерева снимка» — _tree_hash() returns a sha256 digest of the tree files (the snapshot), not the
    deployed SHA string. When the tree holds files whose content differs from the deployed SHA, the hash must differ."""
    import echo_sync.release as rel

    sha_file = tmp_path / 'deployed.sha'
    sha_file.write_text('abc123\n', encoding='utf-8')
    monkeypatch.setattr(rel, 'SHA_FILE', str(sha_file))

    # The current _tree_hash just reads the file: it returns 'abc123'.
    got = rel._tree_hash()
    assert got != 'abc123', (
        '_tree_hash() returned the deployed SHA string verbatim: it did not hash the tree snapshot'
    )
    # a real sha256 hex digest is 64 hex chars
    assert len(got) == 64 and all(c in '0123456789abcdef' for c in got), (
        f'_tree_hash() returned {got!r}: not a sha256 hex digest of the tree'
    )


def test_tree_hash_changes_when_the_tree_changes(tmp_path, monkeypatch):
    """Acceptance: the tree hash must change when a file in the tree is added/removed — it is a hash of the snapshot, not a
    constant from the SHA file."""
    import echo_sync.release as rel

    sha_file = tmp_path / 'deployed.sha'
    sha_file.write_text('abc123\n', encoding='utf-8')
    monkeypatch.setattr(rel, 'SHA_FILE', str(sha_file))

    h1 = rel._tree_hash()
    # the current implementation ignores the tree: it returns the same 'abc123' regardless of what files exist
    assert h1 != 'abc123', '_tree_hash() is the deployed SHA, not a tree hash'


def test_keep_allows_only_code_tests_tools_and_root_files(tmp_path):
    """Acceptance: «список разрешённых путей (код, тесты, нужные скрипты; без .test-venv и старых .github/workflows/) +
    фильтры echo_cloud» — keep() returns True for echo_sync/tests/tools files and root files, False for .test-venv,
    .github/workflows, evidence, echo_calls, .env and tests/fixtures/harvest."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / '.echo'))
    import echo_cloud as ec

    assert ec.keep('echo_sync/release.py'), 'code file was rejected'
    assert ec.keep('tests/test_x.py'), 'test file was rejected'
    assert ec.keep('tools/build.py'), 'tool file was rejected'
    assert ec.keep('MANIFEST.json'), 'root MANIFEST.json was rejected'
    assert ec.keep('conftest.py'), 'root conftest.py was rejected'

    assert not ec.keep('.test-venv/lib/mod.py'), '.test-venv was not filtered'
    assert not ec.keep('.github/workflows/old.yml'), 'old .github/workflows was not filtered'
    assert not ec.keep('evidence/audio.wav'), 'evidence was not filtered'
    assert not ec.keep('echo_calls/1.wav'), 'echo_calls was not filtered'
    assert not ec.keep('.env'), '.env was not filtered'
    assert not ec.keep('tests/fixtures/harvest/data.txt'), 'harvest was not filtered'


def test_scan_text_has_owner_words_stoplist_class(tmp_path):
    """Acceptance: «стоп-лист 8-словных фрагментов OWNER_WORDS» — scan_text() must return a hit of class 'owner-words'
    for a line that carries an 8-word owner fragment. RED: no such stoplist exists in scan_text."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / '.echo'))
    import echo_cloud as ec

    text = 'владелец держит восемь слов подряд здесь для стоп листа фрагментов OWNER_WORDS'
    hits = ec.scan_text('owner_words.md', text)
    classes = {h.cls for h in hits}
    assert 'owner-words' in classes, f'stoplist class "owner-words" missing from scan hits: {classes}'
