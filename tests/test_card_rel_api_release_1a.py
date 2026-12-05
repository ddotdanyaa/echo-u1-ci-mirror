"""rel-api-release.1a: версия выкладки echo_sync. release_info() в build_info.py отдаёт SHA выложенного дерева (из файла BUILD рядом с пакетом) и время запуска процесса (момент импорта модуля, константа)."""
import json
import time

import echo_sync.build_info


def test_release_info_sha_from_build_file(tmp_path):
    (tmp_path / 'BUILD').write_text('a1b2c3d4e5f6\n', encoding='utf-8')
    assert echo_sync.build_info.release_info(root=tmp_path)['sha'] == 'a1b2c3d4e5f6'


def test_release_info_sha_unknown_without_build(tmp_path):
    assert echo_sync.build_info.release_info(root=tmp_path)['sha'] == 'unknown'


def test_release_info_started_at_is_a_constant_and_shape(tmp_path):
    first = echo_sync.build_info.release_info(root=tmp_path)
    second = echo_sync.build_info.release_info(root=tmp_path)
    assert isinstance(first['started_at'], float)
    assert first['started_at'] <= time.time()
    assert first['started_at'] == second['started_at']
    assert set(first) == {'sha', 'started_at'}
    json.dumps(first)
"""rel-api-release.1a: версия выкладки echo_sync. release_info() в build_info.py отдаёт SHA выложенного дерева (первое слово файла BUILD рядом с пакетом, через существующую _build_id_at) и время запуска процесса (момент импорта модуля, константа STARTED_AT, не меняется между вызовами)."""
import json
import time

import echo_sync.build_info


def test_release_info_sha_from_the_build_file(tmp_path):
    (tmp_path / 'BUILD').write_text('a1b2c3d4e5f6\n', encoding='utf-8')
    assert echo_sync.build_info.release_info(root=tmp_path)['sha'] == 'a1b2c3d4e5f6'


def test_release_info_sha_unknown_when_no_build_file(tmp_path):
    assert echo_sync.build_info.release_info(root=tmp_path)['sha'] == 'unknown'


def test_release_info_started_at_is_a_constant_float_and_shape(tmp_path):
    first = echo_sync.build_info.release_info(root=tmp_path)
    second = echo_sync.build_info.release_info(root=tmp_path)
    assert isinstance(first['started_at'], float)
    assert first['started_at'] <= time.time()
    assert first['started_at'] == second['started_at']
    assert set(first) == {'sha', 'started_at'}
    json.dumps(first)
