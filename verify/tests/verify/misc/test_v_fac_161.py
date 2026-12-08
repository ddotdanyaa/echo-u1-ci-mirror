"""fac-161: красные базы — нет данных cloud_context/bank/merged в зеркале (test_go_on_property 10 failed + 122 flaky, test_resume_word, test_stumble_kinds, test_context_followup): решение fac-35 — обезличенный банк в tests/data и путь в этих 4 тестах через одну константу.

Приёмка: test_go_on_property, test_resume_word, test_stumble_kinds, test_context_followup на вершине зелёные в облаке, assert cases не падает.

Тест гонит НАСТОЯЩИЙ ControlledMedia (make_controller из helpers_r07_tails — реальное ухо, реальный провод) на порции настоящего банка из tests/data и проверяет ПОВЕДЕНИЕ из приёмки: читатель контроллера находит место запинки в порции банка, а не заглушку.
"""
import glob
import json
import logging
import tempfile
from pathlib import Path

import pytest

from helpers_r07_tails import make_controller
from echo_sync.portioner import portions
from echo_sync.settings import CALL_SETTINGS

ROOT = Path(__file__).resolve().parents[3]
BANK_DIR = ROOT / 'tests' / 'data' / 'bank'


def _bank_portions():
    found = set()
    for path in sorted(glob.glob(str(BANK_DIR / '*.json'))):
        for entry in json.loads(Path(path).read_text(encoding='utf-8')):
            found.update(p for p in portions(entry['answer'], CALL_SETTINGS) if len(p.split()) >= 4)
    return sorted(found)


@pytest.fixture
def controller():
    log = logging.getLogger('echo-sync')
    level = log.level
    yield make_controller(tempfile.mkdtemp())
    log.setLevel(level)


def test_the_anonymized_bank_exists_at_the_constant_path():
    """Приёмка: «обезличенный банк в tests/data». Банк должен существовать по константному пути tests/data/bank — не пусто, не заглушка."""
    rows = _bank_portions()
    assert rows, f'no anonymized bank portions at {BANK_DIR}: the 4 tests (go_on_property, resume_word, stumble_kinds, context_followup) have no data to drive them'


def test_the_controller_finds_the_stumble_place_in_a_real_bank_portion(controller):
    """Приёмка: «test_stumble_kinds … зелёные». Настоящий контроллер (make_controller) на порции настоящего банка из tests/data должен найти место запинки — поведение, а не наличие файла."""
    bank_portions = _bank_portions()
    assert bank_portions, f'bank at {BANK_DIR} is empty: no portion to feed the controller'
    portion = bank_portions[0]
    said = portion[:6] + ' ' + portion
    found = controller._started(said, portion)
    assert found is not None, f'the controller found no place for a stammer on a real bank portion: {portion[:40]!r}'
    assert found[0] != portion, f'the controller returned the whole portion as the place: {found[0]!r}'
