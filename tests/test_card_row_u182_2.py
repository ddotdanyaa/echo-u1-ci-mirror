"""Карточка ROW-U182.2: проверочный скрипт поля «Как сказал владелец».

Считает строки BACKLOG_ECHO.md с заполненным полем «Как сказал владелец»
в последней ячейке и отклоняет новую строку без этого поля.
"""

import subprocess
import sys

import pytest


def _run_script(script, backlog, extra=None):
    """Запустить проверочный скрипт на копии журнала; вернуть (returncode, stdout)."""
    cmd = [sys.executable, script, str(backlog)]
    if extra:
        cmd.append(extra)
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode, res.stdout


def test_row_without_owner_field_rejected(tmp_path, monkeypatch):
    """Новая строка без поля «Как сказал владелец» отклоняется скриптом.

    До правки кода красный (строка принимается, код 0); после правки
    зелёный (ненулевой код и ID строки в выводе).
    """
    script = "scripts/check_owner_field.py"
    backlog = tmp_path / "BACKLOG_ECHO.md"
    backlog.write_text("| 15.11 | U182 | сказано |\n")
    new_row = "16.11 | U182 | новая строка без поля |"
    code, out = _run_script(script, backlog, new_row)
    assert code != 0, "строка без поля «Как сказал владелец» должна быть отклонена"
    assert "U182" in out, "в выводе должен быть ID строки"


def test_filled_field_count(tmp_path, monkeypatch):
    """Счётчик скрипта совпадает с ручным подсчётом строк с заполненным полем."""
    script = "scripts/check_owner_field.py"
    backlog = tmp_path / "BACKLOG_ECHO.md"
    backlog.write_text(
        "| 15.11 | U182 | «Как сказал владелец»: 19:02 |\n"
        "| 15.11 | U183 | пусто |\n"
        "| 16.11 | U184 | «Как сказал владелец»: 09:11 |\n"
    )
    code, out = _run_script(script, backlog)
    assert code == 0
    assert "2" in out, "счётчик заполненных полей должен совпадать с ручным подсчётом (2)"
"""Карточка ROW-U182.2: проверочный скрипт поля «Как сказал владелец».

Считает строки BACKLOG_ECHO.md с заполненным полем «Как сказал владелец»
в последней ячейке и отклоняет новую/правленую строку без этого поля.
Проверка идёт через настоящий код проекта (scripts/check_owner_field.py
над копией журнала), а не через заглушку.
"""

import subprocess
import sys

import pytest


def _run_script(backlog, extra=None):
    """Запустить проверочный скрипт на копии журнала; вернуть (returncode, stdout)."""
    cmd = [sys.executable, "scripts/check_owner_field.py", str(backlog)]
    if extra:
        cmd.append(extra)
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode, res.stdout


def test_row_without_owner_field_rejected(tmp_path, monkeypatch):
    """Новая строка без поля «Как сказал владелец» отклоняется скриптом.

    До правки кода красный (строка принимается, код 0); после правки
    зелёный (ненулевой код и ID строки в выводе).
    """
    backlog = tmp_path / "BACKLOG_ECHO.md"
    backlog.write_text("| 15.11 | U182 | сказано |\n")
    new_row = "16.11 | U182 | новая строка без поля |"
    code, out = _run_script(backlog, new_row)
    assert code != 0, "строка без поля «Как сказал владелец» должна быть отклонена"
    assert "U182" in out, "в выводе должен быть ID строки"


def test_filled_field_count(tmp_path, monkeypatch):
    """Счётчик скрипта совпадает с ручным подсчётом строк с заполненным полем (15–16.11)."""
    backlog = tmp_path / "BACKLOG_ECHO.md"
    backlog.write_text(
        "| 15.11 | U182 | «Как сказал владелец»: 19:02 |\n"
        "| 15.11 | U183 | пусто |\n"
        "| 16.11 | U184 | «Как сказал владелец»: 09:11 |\n"
    )
    code, out = _run_script(backlog)
    assert code == 0
    assert "2" in out, "счётчик заполненных полей должен совпадать с ручным подсчётом (2)"
