"""fac-165: мусор, который станок влил в дерево продукта 06.12. Пути с символом, которого не держит Windows (двоеточие и др.): дерево claude/one на ноутбуке владельца
не выкачать, выкладка на сервер стоит. Выдуманная таблица звонков и расчётный скрипт в корне - не код продукта. Проверка по списку файлов git, без сети и без ноутбука."""
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
WINDOWS_CANNOT_HOLD = ':*?"<>|'
JUNK = ['ANALYSIS_20261105/E07_3_CALL_TABLE.md', '11_input_coverage_calc.py']


def tracked():
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [p for p in out.split('\0') if p]


def test_no_tracked_path_holds_a_character_windows_cannot_hold():
    bad = [p for p in tracked() if any(ch in p for ch in WINDOWS_CANNOT_HOLD)]
    assert not bad, f'пути, которые Windows не выкачает: {bad}'


def test_the_junk_files_are_gone():
    left = [p for p in JUNK if p in set(tracked())]
    assert not left, f'мусор станка ещё в дереве: {left}'
