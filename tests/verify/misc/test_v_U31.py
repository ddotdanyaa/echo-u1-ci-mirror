"""V U31 (строка бэклога 1671): холодный старт — первая проба 'helper', повторная 'spare'. Приёмка: сравнение стадий открытия двух прогонов (chk vs chk2)."""
import json
import logging
import pytest
from pathlib import Path
import helpers_s6_fault as F
from echo_sync import controlled_host

def _stages_of(home):
    rows = []
    if not (home / 'logs' / 'echo_calls').exists(): return []
    for f in sorted((home / 'logs' / 'echo_calls').glob('*.jsonl')):
        for line in f.read_text(encoding='utf-8').splitlines():
            try: rows.append(json.loads(line))
            except Exception: pass
    return [r for r in rows if r.get('ev') == 'open_stages']

def test_cold_first_open_helper_warm_second_open_spare(tmp_path, monkeypatch):
    """Поведение приёмки: в одном прогоне хоста первая проба после очистки пула (холодная, старт helper оплачен)
    пишет в трассу стадию 'helper', а последующая (тёплая, взятие из того же пула) — стадию 'spare'.
    Красный, пока тёплый open не запишет 'spare' вместо 'helper'."""
    caplog = logging.getLogger()
    controlled_host._SPARES.clear()
    F.patch_clock(monkeypatch)

    async def _run(path, mp):
        async with F.HostRig(path, mp) as host:
            host.api.__file__ = str(Path(path) / 'shared_helper' / 'watch_audio_helper.py')
            # первая проба (холодная)
            await host.handshake()
        return host.home

    home = F.run(lambda: _run(tmp_path / 'chk', monkeypatch))
    rows = _stages_of(home)
    assert rows, f"Трасса обязана содержать open_stages: найдено {rows}"
    cold = rows[-1]
    cold_keys = set(cold.keys())
    
    # сбрасываем home, но сохраняем пул _SPARES (он глобальный)
    # чтобы проба была тёплой, делаем второй rig с тем же api.__file__
    async def _run_warm(path, mp):
        async with F.HostRig(path, mp) as host:
            host.api.__file__ = str(Path(path).parent / 'chk' / 'shared_helper' / 'watch_audio_helper.py')
            await host.handshake()
        return host.home

    warm_home = F.run(lambda: _run_warm(tmp_path / 'chk2', monkeypatch))
    warm_rows = _stages_of(warm_home)
    assert warm_rows, f"Трасса тёплой пробы обязана содержать open_stages: найдено {warm_rows}"
    warm = warm_rows[-1]
    warm_keys = set(warm.keys())

    assert 'helper' in cold_keys and 'spare' not in cold_keys, \
        f"Холодный open обязан записать 'helper', а не 'spare': {sorted(cold_keys)}"
    assert 'spare' in warm_keys and 'helper' not in warm_keys, \
        f"Тёплый open обязан записать 'spare', а не 'helper': {sorted(warm_keys)}"
