from pathlib import Path
from tests.helpers_spoken_diagnostics import run_host

def test_server_address_is_permanent_across_restarts(tmp_path, monkeypatch):
    """
    Acceptance: «Перезапуск моста не меняет адрес в Conduit».
    Тест проверяет, что сервер записывает адрес в файл и этот адрес сохраняется при перезапуске.
    """
    
    shared_data = {'first_address': None}
    
    async def body_first(host):
        import asyncio
        await asyncio.sleep(0.2)
        addr_file = host.home / 'echo-sync' / 'server-address'
        assert addr_file.is_file(), f"Сервер не записал адрес в файл {addr_file}"
        shared_data['first_address'] = addr_file.read_text(encoding='utf-8').strip()

    async def body_second(host):
        import asyncio
        await asyncio.sleep(0.2)
        await asyncio.sleep(0.2)
        addr_file = host.home / 'echo-sync' / 'server-address'
        assert addr_file.is_file(), f"Сервер не записал адрес в файл {addr_file} при повторном запуске"
        second_address = addr_file.read_text(encoding='utf-8').strip()
        assert shared_data['first_address'] == second_address, f"Адрес изменился при перезапуске: {shared_data['first_address']} -> {second_address}"

    # Первый запуск
    run_host(tmp_path, monkeypatch, body_first, handshake=False)
    
    # Второй запуск
    run_host(tmp_path, monkeypatch, body_second, handshake=False)
