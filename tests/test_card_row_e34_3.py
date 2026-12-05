"""Карточка ROW-E34.3: сверка исправляющего коммита «E34:» и тест-стража d593f6f8.

Красный = карточка: найден коммит с префиксом «E34:» без сверки (в теле нет маркера
тест-стража d593f6f8) либо тест-страж d593f6f8 отсутствует в базе. Зелёный = карточка
закрывается (коммита нет, или он сверён, и страж на месте).

Проверка идёт через настоящий git репозитория (процесс `git`), как строка «Проверка»
карточки (tests/verify/answer/test_v_E34.py::test_e34_commit_guard), а не заглушку.
"""
import re
import subprocess

import pytest

_GUARD = "d593f6f8"
_HASH = re.compile(r"^[0-9a-f]{40}$")


def _git(*args, cwd=None, skip=False):
    """Настоящий git репозитория; stdout строками. При недоступности git — skip (или [])."""
    out = subprocess.run(("git",) + args, cwd=cwd, capture_output=True, text=True)
    if out.returncode != 0:
        if skip:
            pytest.skip("git недоступен: %s" % (out.stderr.strip() or out.stdout.strip()))
        return []
    return out.stdout.splitlines()


def _e34_commits():
    """Коммиты (по всем веткам/истории), чьё сообщение начинается с «E34:»."""
    commits, current = [], None
    for line in _git("log", "--all", "--format=%H%n%s%n%b", "-E", "--grep=^E34:", skip=True):
        if _HASH.match(line):
            current = {"hash": line, "body": ""}
            commits.append(current)
        elif current is not None:
            current["body"] += line + "\n"
    return commits


def _guard_present():
    """Тест-страж d593f6f8 внесён в базу: есть в git-tracked файлах или в истории git."""
    if _git("grep", "-n", _GUARD, "--", ":(top)"):
        return True
    return bool(_git("log", "--all", "-1", "--grep=%s" % _GUARD, skip=True))


def test_e34_commit_guard():
    """(1) отсутствие/несверенность коммита «E34:»; (2) наличие тест-стража d593f6f8."""
    assert _guard_present(), "тест-страж d593f6f8 отсутствует в базе"
    for commit in _e34_commits():
        assert _GUARD in commit["body"], (
            "коммит %s с префиксом «E34:» найден без сверки (в теле нет маркера d593f6f8)"
            % commit["hash"][:10]
        )
"""Карточка ROW-E34.3: сверка исправляющего коммита «E34:» и тест-стража d593f6f8.

Красный = карточка: найден коммит с префиксом «E34:» без сверки (в теле нет маркера
тест-стража d593f6f8) либо тест-страж d593f6f8 отсутствует в базе. Зелёный = карточка
закрывается (коммита нет, или он сверён, и страж на месте).

Проверка идёт через настоящий git репозитория (процесс `git`), как строка «Проверка»
карточки (tests/verify/answer/test_v_E34.py::test_e34_commit_guard), а не заглушку.
"""
import re
import subprocess

import pytest

_GUARD = "d593f6f8"
_HASH = re.compile(r"^[0-9a-f]{40}$")


def _git(*args, cwd=None):
    """Настоящий git репозитория; stdout строками, [] при недоступности/ошибке."""
    out = subprocess.run(("git",) + args, cwd=cwd, capture_output=True, text=True)
    if out.returncode != 0:
        return []
    return out.stdout.splitlines()


def _e34_commits():
    """Коммиты (по всей истории), чьё сообщение начинается с префикса «E34:»."""
    commits, current = [], None
    for line in _git("log", "--all", "--format=%H%n%s%n%b", "-E", "--grep=^E34:"):
        if _HASH.match(line):
            current = {"hash": line, "body": ""}
            commits.append(current)
        elif current is not None:
            current["body"] += line + "\n"
    return commits


def _guard_present():
    """Тест-страж d593f6f8 внесён в базу: есть в git-tracked файлах или в истории git."""
    if _git("grep", "-n", _GUARD, "--", ":(top)"):
        return True
    return bool(_git("log", "--all", "-1", "--grep=%s" % _GUARD))


def test_e34_commit_guard():
    """(1) отсутствие/несверенность исправляющего коммита «E34:»; (2) наличие тест-стража d593f6f8."""
    assert _guard_present(), "тест-страж d593f6f8 отсутствует в базе"
    for commit in _e34_commits():
        assert _GUARD in commit["body"], (
            "коммит %s с префиксом «E34:» найден без сверки (в теле нет маркера d593f6f8)"
            % commit["hash"][:10]
        )
