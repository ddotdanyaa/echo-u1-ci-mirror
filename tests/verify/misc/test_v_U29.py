"""V U29 (backlog row 1669): bank coverage by photo calculated by script.

Row: «Фото (налоги, 2 набора; бухучёт: проводка → карточки → ГК → ОСВ → баланс → ОФР; расхождение сч. 43 на
IMG_3649/IMG_3652): сверка с банком, дубли, номер/вариант/источник/дата, устные формулировки; часть примеров на перенос».
Acceptance: «покрытие банка по фото посчитано скриптом; задачи с проверкой расчётом».

The bank audit script (``tools.bank_audit``) must compute a photo coverage metric: what fraction of the bank's rows are
covered by the photo sets (the tax photos — 2 sets; the accounting photos IMG_3649/IMG_3652). A row is covered when its
source names a photo (``IMG_*``); the coverage is the count of covered rows over the total rows audited.

Drives the REAL ``tools.bank_audit`` (the real audit rule from the repo) against synthetic bank rows. Red now:
``audit()`` returns only number/alt/first/unit/source/volatile — no photo coverage is calculated. Not run on the laptop.
"""
import io
import json
import contextlib
from pathlib import Path

import pytest

from tools import bank_audit as ba

ROOT = Path(__file__).resolve().parents[3]


def _rows():
    """Four bank rows: three sourced from a photo (IMG_*), one without a photo source."""
    return [
        {'id': 'a', 'q': 'что такое ндс', 'answer': 'Налог на добавленную стоимость, 20%', 'source': 'IMG_3649'},
        {'id': 'b', 'q': 'что такое усн', 'answer': 'Упрощённая система, 6%', 'source': 'IMG_3652'},
        {'id': 'c', 'q': 'что такое есхн', 'answer': 'Единый сельхозналог', 'source': 'IMG_3649'},
        {'id': 'd', 'q': 'что такое госпошлина', 'answer': 'Государственная пошлина', 'source': ''},
    ]


def test_bank_audit_has_a_photo_coverage_function():
    """Acceptance: the script carries a ``photo_coverage`` function (the coverage rule lives in the code, not in a doc)."""
    assert hasattr(ba, 'photo_coverage'), 'U29: bank_audit has no photo_coverage — the coverage rule is not in the script'
    fn = ba.photo_coverage
    assert callable(fn), f'U29: photo_coverage must be callable, got {type(fn)}'


def test_photo_coverage_counts_rows_with_photo_source():
    """Acceptance: «покрытие банка по фото посчитано» — of 4 rows, 3 name a photo source (IMG_*); the coverage is 0.75."""
    assert hasattr(ba, 'photo_coverage'), 'U29: bank_audit has no photo_coverage function'
    cov = ba.photo_coverage(_rows())
    assert isinstance(cov, (int, float)), f'U29: photo_coverage must return a number, got {type(cov)}'
    assert cov == 0.75, f'U29: expected photo coverage 0.75 (3 of 4 rows have an IMG_* source), got {cov}'


def test_photo_coverage_is_zero_when_no_row_names_a_photo():
    """A bank with no photo sources has coverage 0 (the metric is computed, not assumed)."""
    assert hasattr(ba, 'photo_coverage'), 'U29: bank_audit has no photo_coverage function'
    rows = [{'id': 'x', 'q': 'q', 'answer': 'a', 'source': 'Контрольная работа 2'}]
    cov = ba.photo_coverage(rows)
    assert cov == 0, f'U29: a bank with no photo sources must have coverage 0, got {cov}'


def test_audit_returns_photo_coverage_in_its_findings():
    """Acceptance: ``audit()`` (the script's main entry) returns the photo coverage alongside the other findings."""
    res = ba.audit(_rows())
    assert 'photo' in res, f'U29: audit() does not return photo coverage (keys: {sorted(res)})'
    assert isinstance(res['photo'], (int, float)), f'U29: audit() photo must be a number, got {type(res["photo"])}'
    assert res['photo'] == 0.75, f'U29: audit() photo coverage must be 0.75, got {res["photo"]}'


def test_the_script_main_prints_the_photo_coverage(tmp_path):
    """Acceptance: running the script on a bank file prints the photo coverage (the owner reads the script output)."""
    bank_file = tmp_path / 'bank.json'
    bank_file.write_text(json.dumps(_rows()), encoding='utf-8')
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ba.main(['--bank-dir', str(tmp_path), '--bank', 'bank.json'])
    out = buf.getvalue()
    assert 'photo' in out, f'U29: the script output does not mention photo coverage: {out[:300]}'
