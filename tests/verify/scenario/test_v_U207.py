"""V5 U207: ONE short universal scenario of a call of 3-5 minutes with many problems at once: ``tests/test_universal_scenario.py``.

Backlog (U207, open, 06.12 13:56; owner 16.11 15:09: «какой-то идеально короткий универсальный тест… сценарий разговора типа на 3, например, минуты или на 5 минут, где просто за эти 5 минут можно было бы засунуть там 1000
различных проблем»): «файл `tests/test_universal_scenario.py` существует, занимает ≤5 минут на ноутбуке или одну облачную минуту-две; проверяет ≥15 различных классов проблем из `КАРТА_ПРОБЛЕМ.md` (список классов в шапке
файла); идёт через настоящий ControlledMedia; на нарочно сломанном классе падает».
Checked here: the file is in the tree; its head lists at least 15 different classes (R01-R12 style); it drives the real controller through the worlds of the tests; it passes by itself in five minutes (the cloud's minute or two).
The case «falls on a class broken on purpose» is the independent critic's, with the file. Not run on the laptop.
"""
import ast
import os
import re
import subprocess
import sys
import time

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(_TESTS, 'test_universal_scenario.py')
CLASS_ID = re.compile(r'\b[RЕE]\d{2}\b')


def source():
    assert os.path.exists(TARGET), 'tests/test_universal_scenario.py is not in the tree'
    with open(TARGET, encoding='utf-8') as handle:
        return handle.read()


def test_the_file_of_the_universal_scenario_is_in_the_tree():
    assert len(source()) > 500


def test_the_head_of_the_file_lists_at_least_fifteen_different_classes_of_problems():
    head = ast.get_docstring(ast.parse(source())) or ''
    classes = {c.replace('Е', 'E') for c in CLASS_ID.findall(head)}
    assert len(classes) >= 15, f'the head of the file names {len(classes)} classes: {sorted(classes)}'


def test_the_scenario_goes_through_the_real_controlled_media():
    text = source()
    assert 'ControlledMedia' in text or 'helpers_s6_state' in text or 'test_h3_tempo' in text, 'the scenario does not drive the real controller'
    assert 'tests/verify' not in text and 'skip(' not in text and 'xfail' not in text


def test_the_scenario_passes_by_itself_within_five_minutes():
    began = time.monotonic()
    done = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-p', 'no:xdist', '--timeout=300', TARGET], capture_output=True, text=True, timeout=330, cwd=os.path.dirname(_TESTS))
    took = time.monotonic() - began
    assert done.returncode == 0, 'the universal scenario does not pass by itself:\n' + done.stdout[-1500:]
    assert took <= 300, f'the scenario took {took:.0f} s, more than five minutes'
