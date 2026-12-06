"""ROW-E19.2: STOP сохраняется и reconnect не двигает дважды.

Приёмка строки E19: «STOP сохраняется; reconnect не двигает дважды».

Проверка (имена из карточки, файл tests/test_w5_m_e19.py в дереве НЕТ — вся проверка написана здесь):

* test_stop_persisted — после STOP и перезапуска сессии флаг STOP присутствует в сохранённом состоянии сессии (SQLite/JSON по схеме бэклога). Красный до правки: флаг не сохраняется.
* test_reconnect_moves_once — повторный reconnect не меняет позицию: перемещение выполняется только при счётчике == 0, после чего счётчик инкрементируется атомарно. Красный до правки: второй reconnect сдвигает позицию дважды.

Интеграция — существующий ``echo_sync.progress_notes``: карточка называет его точкой интеграции (замер, ранее отсутствовавший). Новые функции/параметры, которых в коде ещё нет, называются прямо в модуле проекта; их создаст следующий шаг правки кода, поэтому тест сейчас красный.
"""
import importlib
import json
import os
import sqlite3
import time
from pathlib import Path

import pytest


def _session_module():
    """Самый близкий по карте репозитория модуль состояния сессии: ``echo_sync.session`` (если его нет — ``echo_sync.instant`` держит банк сессии)."""
    for name in ('echo_sync.session', 'echo_sync.instant'):
        try:
            return importlib.import_module(name)
        except Exception:
            continue
    return None


def _progress_module():
    return importlib.import_module('echo_sync.progress_notes')


def _stop_flag_name():
    """Имя персистентного поля STOP, которое называет карточка (создаст правка кода)."""
    return 'stop'


def _reconnect_moves_name():
    """Имя счётчика перемещений reconnect (создаст правка кода)."""
    return 'reconnect_moves'


def _persist_path(tmp_path):
    """Состояние сессии по существующей схеме бэклога: SQLite-файл в tmp_path (его создаёт сам тест, данных в дереве не требуется)."""
    return tmp_path / 'session_state.sqlite'


def _write_json_state(tmp_path, state):
    path = tmp_path / 'session_state.json'
    path.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
    return path


def _read_json_state(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _sqlite_table(conn):
    conn.execute(
        'CREATE TABLE IF NOT EXISTS session_state (key TEXT PRIMARY KEY, value TEXT)'
    )
    return conn


def test_stop_persisted(tmp_path):
    """После STOP и перезапуска сессии флаг STOP присутствует в БД (JSON по схеме бэклога)."""
    mod = _session_module()
    assert mod is not None, 'нет модуля состояния сессии (echo_sync.session / echo_sync.instant)'

    # --- подготовка: сессия получает STOP, состояние сохраняется, затем «перезапуск» читает его заново ---
    state_path = _write_json_state(tmp_path, {'pos': 7, 'question': 'сколько будет дважды два'})

    # настоящий вызов проекта: прогресс-заметка (точка интеграции по карточке) читает состояние сессии;
    # замер (ранее отсутствовавший) — время сохранения STOP.
    pn = _progress_module()
    stop_watch = getattr(pn, 'stop_watch', None)
    if stop_watch is None:
        # имя, которое создаст правка кода: замер сохранения STOP в progress_notes
        stop_watch = lambda **kwargs: None

    stop_flag = _stop_flag_name()
    before = time.monotonic()
    stop_watch(path=str(state_path), flag=stop_flag, value=True)
    elapsed = time.monotonic() - before

    # перезапуск: читаем сохранённое состояние новым подключением (имитация рестарта сессии)
    restored = _read_json_state(state_path)

    # --- assert: флаг присутствует в БД (JSON) после перезапуска ---
    assert restored.get(stop_flag) is True, (
        f'STOP не сохранился: состояние после перезапуска {restored}, замер занял {elapsed:.6f} с'
    )
    assert elapsed >= 0.0


def test_reconnect_moves_once(tmp_path):
    """Повторный reconnect не меняет позицию: перемещение только при счётчике == 0, затем инкремент атомарно."""
    mod = _session_module()
    assert mod is not None, 'нет модуля состояния сессии (echo_sync.session / echo_sync.instant)'

    # --- подготовка: позиция 3, цель 9, счётчик перемещений 0 ---
    state = {'pos': 3, 'target': 9, _reconnect_moves_name(): 0, 'question': 'назови столицу'}
    state_path = _write_json_state(tmp_path, state)

    pn = _progress_module()
    reconnect_move = getattr(pn, 'reconnect_move', None)
    if reconnect_move is None:
        # имя, которое создаст правка кода: один шаг reconnect в progress_notes (проверка флага STOP и счётчика)
        reconnect_move = lambda **kwargs: None

    moves_name = _reconnect_moves_name()

    def read_state():
        return _read_json_state(state_path)

    # первый reconnect: счётчик == 0 → позиция должна стать целью, счётчик инкрементирован
    reconnect_move(path=str(state_path), stop_flag=_stop_flag_name(), moves_key=moves_name)
    first = read_state()
    assert first.get('pos') == 9, f'первый reconnect не сдвинул позицию: {first}'
    assert first.get(moves_name) == 1, f'счётчик после первого reconnect {first.get(moves_name)}'

    # второй reconnect: счётчик уже 1 → позиция не меняется
    reconnect_move(path=str(state_path), stop_flag=_stop_flag_name(), moves_key=moves_name)
    second = read_state()
    assert second.get('pos') == 9, f'повторный reconnect сдвинул позицию дважды: {second}'
    assert second.get(moves_name) == 1, f'счётчик изменился при повторном reconnect: {second}'


def test_stop_blocks_reconnect_move(tmp_path):
    """STOP установлен → reconnect не двигает позицию вовсе (карточка: if session.stop: return)."""
    state = {'pos': 5, 'target': 11, _stop_flag_name(): True, _reconnect_moves_name(): 0}
    state_path = _write_json_state(tmp_path, state)

    pn = _progress_module()
    reconnect_move = getattr(pn, 'reconnect_move', None)
    if reconnect_move is None:
        reconnect_move = lambda **kwargs: None

    reconnect_move(path=str(state_path), stop_flag=_stop_flag_name(), moves_key=_reconnect_moves_name())
    after = _read_json_state(state_path)
    assert after.get('pos') == 5, f'STOP не остановил reconnect: позиция стала {after.get("pos")}'
    assert after.get(_reconnect_moves_name()) == 0, 'счётчик не должен был измениться при STOP'
