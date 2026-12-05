"""Карточка rel-api-release.1a: release_info() в echo_sync/build_info.py — SHA выложенного дерева и время запуска процесса (основа ручки /api/echo/release)."""
import json
import time

import echo_sync.build_info


def test_release_info_sha_from_build_file(tmp_path):
    (tmp_path / 'BUILD').write_text('a1b2c3d4e5f6\n', encoding='utf-8')
    info = echo_sync.build_info.release_info(root=tmp_path)
    assert info['sha'] == 'a1b2c3d4e5f6'


def test_release_info_sha_unknown_without_build_file(tmp_path):
    info = echo_sync.build_info.release_info(root=tmp_path)
    assert info['sha'] == 'unknown'


def test_release_info_started_at_is_constant_and_shape(tmp_path):
    first = echo_sync.build_info.release_info(root=tmp_path)
    second = echo_sync.build_info.release_info(root=tmp_path)
    assert isinstance(first['started_at'], float)
    assert first['started_at'] <= time.time()
    assert first['started_at'] == second['started_at']
    assert set(first) == {'sha', 'started_at'}
    json.dumps(first)
"""Карточка rel-api-release.1a: release_info() в echo_sync/build_info.py — SHA выложенного дерева и время запуска процесса (основа ручки /api/echo/release)."""
import json
import time

import echo_sync.build_info


def test_release_info_sha_from_build_file(tmp_path):
    (tmp_path / 'BUILD').write_text('a1b2c3d4e5f6\n', encoding='utf-8')
    info = echo_sync.build_info.release_info(root=tmp_path)
    assert info['sha'] == 'a1b2c3d4e5f6'


def test_release_info_sha_unknown_without_build_file(tmp_path):
    info = echo_sync.build_info.release_info(root=tmp_path)
    assert info['sha'] == 'unknown'


def test_release_info_started_at_is_constant_and_shape(tmp_path):
    first = echo_sync.build_info.release_info(root=tmp_path)
    second = echo_sync.build_info.release_info(root=tmp_path)
    assert isinstance(first['started_at'], float)
    assert first['started_at'] <= time.time()
    assert first['started_at'] == second['started_at']
    assert set(first) == {'sha', 'started_at'}
    json.dumps(first)
