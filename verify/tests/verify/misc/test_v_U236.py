"""V U236 (backlog row 1893): закрытие строки сверяется с первоисточником.

Приёмка: в каждой отметке «сделано» должна быть ссылка на строку слов владельца (``OWNER_WORDS.md``) и отметка «сверено».
Проверяющий открывает дословную цитату и сравнивает с результатом; расхождение — возврат.

Тест гоняет НАСТОЯЩИЙ ``EchoEngine.record_decision`` (хост ветки claude/one) и проверяет ПОВЕДЕНИЕ:
запись для вердикта «сделано» несёт ``owner_words`` и ``verified``, а для других вердиктов — не несёт.
Не проверяет наличие строки кода и не читает исходник.

Красный на текущем коде: ``record_decision`` не пишет ``owner_words``/``verified`` вовсе.
Зелёным делается правкой ТОЛЬКО ``echo_sync/engine.py`` (ветка записи для ``сделано``), не трогая префикс
``есть в ruflo:`` для остальных вердиктов — его ждут соседние тесты (test_card_row_u208_1 и др.).
"""
import json
from pathlib import Path

import pytest

from echo_sync.engine import EchoEngine


def _lines(path_str):
    return [json.loads(line) for line in Path(path_str).read_text(encoding='utf-8').splitlines() if line.strip()]


def test_done_mark_carries_owner_words_and_verified(tmp_path):
    """Приёмка: отметка «сделано» несёт ссылку на слова владельца и «сверено»."""
    log_path = str(tmp_path / 'decisions_done.jsonl')
    host = EchoEngine(path=str(tmp_path / 'u236.db'))

    host.record_decision('U236', 'сделано', {'U236'}, log_path)

    rec = _lines(log_path)[0]
    # Вердикт обязан остаться «сделано» (допускается префикс «есть в ruflo:» — его ждут соседние тесты).
    assert 'сделано' in rec['verdict'], f"verdict lost 'сделано': {rec['verdict']!r}"
    # Главное поведение: ссылка на первоисточник и отметка сверки.
    assert rec.get('owner_words') == '⟦OWNER_WORDS.md:1⟧', f"missing owner_words link: {rec.get('owner_words')!r}"
    assert rec.get('verified') == 'сверено', f"missing verified mark: {rec.get('verified')!r}"


def test_other_marks_do_not_carry_closure_metadata(tmp_path):
    """Приёмка: только «сделано» получает ссылку и отметку; другие вердикты — нет."""
    log_path = str(tmp_path / 'decisions_other.jsonl')
    host = EchoEngine(path=str(tmp_path / 'u236_other.db'))

    verdict = 'не сделано'
    host.record_decision('U236', verdict, {'U236'}, log_path)

    rec = _lines(log_path)[0]
    assert 'owner_words' not in rec, "owner_words must not appear for non-done verdicts"
    assert 'verified' not in rec, "verified must not appear for non-done verdicts"
    assert rec['verdict'] == f'есть в ruflo: {verdict}', f"verdict prefix broken: {rec['verdict']!r}"


def test_checked_rows_are_recorded_as_list(tmp_path):
    """Соседнее поведение: список проверенных строк пишется как есть."""
    log_path = str(tmp_path / 'decisions_checked.jsonl')
    host = EchoEngine(path=str(tmp_path / 'u236_checked.db'))

    checked_set = {'U236', 'U235'}
    host.record_decision('U236', 'сделано', checked_set, log_path)

    rec = _lines(log_path)[0]
    assert set(rec['checked']) == checked_set, f"checked rows lost: {rec['checked']}"
