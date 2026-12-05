"""Карточка ROW-W14.1.3: предстартовая проверка условий облачного старта (зелёный/красный).

Проверяет исполняемый шлюз ``scripts/check_cloud_start.py`` через настоящий код
проекта (файлы репозитория, которые скрипт читает при облачном старте): exit 0 —
зелёный (все семь условий строки W14.1 выполнены, старт разрешён), exit 1 —
красный (старт запрещён) с печатью имён невыполненных условий. До правки кода
скрипта тест красный (нужного поведения ещё нет), после правки — зелёный.

Условия строго из строки: (1) base_fresh_and_named, (2) queue_copy_current,
(3) wave1_first_line_is_P16, (4) claude_names_A1_writer, (5) not_duplicate_C2,
(6) calls_texts_D14, (7) no_heavy_cloud_work.
"""

import os
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(REPO_ROOT, "scripts", "check_cloud_start.py")


def _write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _run_gate(env=None):
    """Запустить шлюз из корня репозитория; вернуть (returncode, stdout)."""
    proc = subprocess.run(
        [sys.executable, GATE],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        env=env or os.environ.copy(),
    )
    return proc.returncode, proc.stdout


@pytest.fixture
def cloud_home(tmp_path, monkeypatch):
    """Подменить облачный каталог (CLOUD_HOME) на временный с файлами проверки."""
    home = tmp_path / "cloud_home"
    home.mkdir()
    monkeypatch.setenv("CLOUD_HOME", str(home))
    return home


def _green(home):
    """Разложить все семь условий в зелёное состояние (база 19a6b9f, очередь 21:56, Р-16, A1)."""
    # (1) база не старше последней принятой головы и названа в задании
    _write(home / "BASE_HEAD", "19a6b9f\n")
    _write(home / "HEAD", "19a6b9f\n")
    _write(home / "TASK_NAME", "ROW-W14.1.3\n")
    # (2) копия очереди текущая
    _write(home / "QUEUE_COPY", "21:56\n")
    _write(home / "QUEUE_NOW", "21:56\n")
    # (3) первая строка WAVE1.md — Р-16
    _write(home / "WAVE1.md", "Р-16\n")
    # (4) CLAUDE.md называет A1 писателем контроллера (строка 11)
    _write(home / "CLAUDE.md", "".join(["\n"] * 10 + ["A1 — писатель контроллера.\n"]))
    # (5) задача не дублирует С2
    _write(home / "TASK_KIND", "W14\n")
    # (6) тексты звонков по D-14
    _write(home / "CALL_TEXTS", "D-14\n")
    # (7) облачная сессия не получает тяжёлую работу (лёгкое задание, U106)
    _write(home / "WORK_WEIGHT", "light\n")


class TestCloudStartGate:
    def test_gate_green_when_all_conditions_met(self, cloud_home):
        _green(cloud_home)
        rc, out = _run_gate()
        assert rc == 0, f"ожидался exit 0 (зелёный, старт разрешён), получен {rc}; вывод:\n{out}"

    def test_gate_red_when_base_stale_or_P16_missing(self, cloud_home):
        _green(cloud_home)
        # база 227f594 старше головы (условие 1 падает) и первая строка не Р-16 (условие 3)
        _write(cloud_home / "BASE_HEAD", "227f594\n")
        _write(cloud_home / "WAVE1.md", "не-Р-16\n")
        rc, out = _run_gate()
        assert rc == 1, f"ожидался exit 1 (красный, старт запрещён), получен {rc}; вывод:\n{out}"
        assert "base_fresh_and_named" in out or "wave1_first_line_is_P16" in out, out

    def test_gate_blocks_heavy_cloud_work(self, cloud_home):
        _green(cloud_home)
        # тяжёлое задание в облачной сессии (условие 7 падает, U106)
        _write(cloud_home / "WORK_WEIGHT", "heavy\n")
        rc, out = _run_gate()
        assert rc == 1, f"ожидался exit 1 (красный), получен {rc}; вывод:\n{out}"
        assert "no_heavy_cloud_work" in out, out
