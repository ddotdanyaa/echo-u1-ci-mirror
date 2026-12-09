"""V U246 (BACKLOG_ECHO.md:3022): замок рестарта serve:9131 — пробный рестарт показывает PID + runtime SHA + профиль.

Приёмка: «пробный рестарт (в изолированной среде) показывает PID + runtime SHA + профиль, двойных рестартов 0, откат проверен».

Тест гонит НАСТОЯЩИЙ хост (controlled_host.serve через helpers_s6_fault.HostRig, тот же путь, что звонок):
фикстуры кита (run_host из tests.helpers_spoken_diagnostics), поддельные телефон/облако/SAPI, виртуальное время.
Проверяет ОДНО поведение из приёмки: после старта хоста лог echo-sync показывает PID процесса.

Красный на текущем коде: строка 325 controlled_host.py пишет 'echo-sync loaded build=... code=... prompt=... flags=...'
без PID — сторож рестарта не может узнать, какой процесс держит порт.
"""
import logging
import os


from tests.helpers_spoken_diagnostics import run_host


def test_serve_start_log_records_the_process_pid(tmp_path, monkeypatch):
    """Acceptance: «пробный рестарт … показывает PID» — the serve host must log its own process PID at startup,
    so a restart watcher reading the log can tell which process holds the port and detect a double restart."""
    logger = logging.getLogger('echo-sync')
    records = []

    class CaptureHandler(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    handler = CaptureHandler()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    try:
        async def body(host):
            def has_start_line():
                return any('echo-sync loaded' in msg for msg in records)

            assert await host.until(has_start_line, 15), 'serve did not log its start'
            log_text = '\n'.join(records)
            pid_str = str(os.getpid())
            assert pid_str in log_text, (
                f'serve start log does not record the PID {pid_str}; '
                f'log: {log_text!r}'
            )

        run_host(tmp_path, monkeypatch, body, handshake=True)
    finally:
        logger.removeHandler(handler)
