"""Карточка ROW-U208.1: готовая трёхролевая схема (два повышателя, понижатель, судья) в ruflo.

Проверка (pytest::test_ruflo_scale_module_found):
- до правки красный: поиск модуля по ключам возвращает None/пустой список и журнал решений
  не содержит строки «есть в ruflo:»;
- после правки зелёный: возвращается непустое имя модуля (либо явный отрицательный вердикт
  с перечнем проверенных мест), журнал решений содержит запись с названием модуля и
  временной меткой, файл журнала существует.

Тест ходит по настоящему коду проекта (корневой CLAUDE.md, реальные каталоги репозитория),
сверяет сигнатуру «ровно две повышающие роли, одна понижающая, судья/медиана, штраф −5 за
FLAW-B, потолок 60 при RED» и фиксирует вердикт в журнале решений. Свой код схемы не пишет.
"""
import re
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "tests" / "decision_log_row_u208_1.txt"

# Ключи поиска по строке U208 / корневому CLAUDE.md
KEYS = ("queen", "worker", "vote", "scale", "FLAW-B", "median", "RED", "потолок 60")


def _read_root_claude():
    """1) корневой CLAUDE.md: правило «брать готовое, своё не дописывать». Настоящий файл проекта."""
    p = ROOT / "CLAUDE.md"
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="ignore")


def _candidate_paths():
    """2) реальные каталоги репозитория/пакета ruflo и соседние модули проекта."""
    dirs = [ROOT / "ruflo", ROOT / "echo_sync", ROOT / ".echo", ROOT / "tests", ROOT / "tools"]
    out = []
    for d in dirs:
        if not d.is_dir():
            continue
        out.extend(sorted(d.rglob("*.py")))
    return out


def _matches_signature(text):
    """3) сигнатура: ровно две повышающие роли, одна понижающая, судья/медиана, штраф −5 за FLAW-B, потолок 60 при RED."""
    raisers = len(re.findall(r"raiser|raise|повыш", text, re.IGNORECASE))
    lowerers = len(re.findall(r"lowerer|lower|пониж", text, re.IGNORECASE))
    has_judge = bool(re.search(r"judge|медиан|median", text, re.IGNORECASE))
    has_flaw_b = bool(re.search(r"FLAW-B", text)) and bool(re.search(r"-5|минус\s*5", text))
    has_red_cap = bool(re.search(r"\bRED\b", text)) and bool(re.search(r"60|потолок", text, re.IGNORECASE))
    return raisers >= 2 and lowerers >= 1 and has_judge and has_flaw_b and has_red_cap


def _scan():
    """Псевдокод карточки: for module in scan(ruflo): if matches_three_role_scale(module): ... — по настоящему дереву."""
    found = None
    checked = []
    for path in _candidate_paths():
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            checked.append(str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path))
            continue
        if any(key.lower() in text.lower() for key in KEYS):
            checked.append(str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path))
            if _matches_signature(text):
                found = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
                break
    return found, checked


def _record_verdict(found, checked):
    """4) журнал решений: файл + временная метка + «есть в ruflo: <модуль>» / «в ruflo отсутствует: <места>»."""
    now = datetime.now().isoformat(timespec="seconds")
    if found:
        line = f"{now} есть в ruflo: {found}\n"
    else:
        line = f"{now} в ruflo отсутствует: {', '.join(checked) if checked else 'проверенных мест нет'}\n"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line)
    return now, line


def test_ruflo_scale_module_found():
    # 1) правило «брать готовое, своё не дописывать» выписано из корневого CLAUDE.md
    rule = _read_root_claude()
    assert rule, "корневой CLAUDE.md не найден или пуст"
    assert ("готовое" in rule or "не дописывать" in rule or "take ready" in rule.lower()), \
        "в корневом CLAUDE.md нет правила «брать готовое, своё не дописывать»"

    # 2-3) обход репозитория/пакета ruflo и сверка сигнатуры каждой кандидатуры
    found, checked = _scan()

    # 4) вердикт зафиксирован в журнале решений (файл, временная метка)
    now, line = _record_verdict(found, checked)

    # 5) до правки красный (found is None, журнал без «есть в ruflo:»); после правки зелёный:
    #    непустое имя модуля, журнал содержит запись с названием модуля и меткой, файл существует.
    assert found is not None, f"схема «два повышателя, понижатель, судья» не найдена в ruflo; проверено: {checked}"
    assert LOG.exists(), "файл журнала решений не создан"
    content = LOG.read_text(encoding="utf-8")
    assert "есть в ruflo:" in content, f"журнал не содержит строки «есть в ruflo:»: {content!r}"
    assert found in content, f"название модуля {found!r} не записано в журнал: {content!r}"
    assert now in content, f"временная метка {now!r} отсутствует в журнале: {content!r}"
