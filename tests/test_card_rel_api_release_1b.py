"""Карточка rel-api-release.1b: Проверка версии при выкладке (-StrictVersion).

``strict_version_check`` в ``echo_sync/build_info.py`` сверяет SHA выложенного
дерева (release_info(root)['sha']) с ожидаемым; при несовпадении ok=False (откат
выкладки - отдельная работа вне этой карточки). До правки кода функции нет -
тест красный; после правки зелёный. Тест идёт через настоящий код проекта.
"""
import pathlib

import pytest

from echo_sync.build_info import strict_version_check


def _write_build(root, text):
    pathlib.Path(root, 'BUILD').write_text(text, encoding='utf-8')


def test_build_matches_full_sha_ok(tmp_path):
    _write_build(tmp_path, 'a1b2c3d4e5f6')
    got = strict_version_check('a1b2c3d4e5f6aaaaaaaa', root=str(tmp_path))
    assert got['ok'] is True
    assert got['expected'] == 'a1b2c3d4e5f6'
    assert got['actual'] == 'a1b2c3d4e5f6'


def test_build_mismatched_sha_ok_false(tmp_path):
    _write_build(tmp_path, 'a1b2c3d4e5f6')
    got = strict_version_check('ffffffffffff', root=str(tmp_path))
    assert got['ok'] is False
    assert got['actual'] == 'a1b2c3d4e5f6'


def test_no_build_ok_false_even_with_unknown_expected(tmp_path):
    got = strict_version_check('unknown', root=str(tmp_path))
    assert got['ok'] is False


@pytest.mark.parametrize('expected', ['', 'zzz'])
def test_empty_or_nonhex_expected_ok_false_no_exception(tmp_path, expected):
    _write_build(tmp_path, 'a1b2c3d4e5f6')
    got = strict_version_check(expected, root=str(tmp_path))
    assert got['ok'] is False
