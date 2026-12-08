"""fac-162: красные базы — 4 файла не собираются (ERROR сбора): нет ext_why_c24.json, cloud_context/safe/review_cloud_patch.py, cloud_context/scripts/, tests/fixtures/harvest_scenes/scenes.json (test_c24_ext_why, test_w9_safe_review, test_w3_scenes, test_u14_recall_rule).

Приёмка: 0 ERROR сбора у этих 4 файлов в прогоне вершины. Тест гонит настоящий pytest --collect-only на этих четырёх файлах и проверяет, что сбор проходит без ошибок (ПОВЕДЕНИЕ: файлы собираются, а не текст исходника). Красный сейчас: четыре файла падают на FileNotFoundError/ModuleNotFoundError при сборе."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

THE_FOUR = [
    'tests/test_c24_ext_why.py',
    'tests/test_w9_safe_review.py',
    'tests/test_w3_scenes.py',
    'tests/test_u14_recall_rule.py',
]


def _collect():
    """Run pytest --collect-only on the four files; return (stdout, stderr, returncode)."""
    cmd = [sys.executable, '-m', 'pytest', '--collect-only', '-q'] + THE_FOUR
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return proc.stdout, proc.stderr, proc.returncode


def test_the_four_files_collect_without_errors():
    """Acceptance: 0 ERROR сбора у этих 4 файлов в прогоне вершины."""
    stdout, _, _ = _collect()
    errors = [line for line in stdout.splitlines() if line.startswith('ERROR ')]
    assert not errors, f'{len(errors)} collection error(s) in the four files:\n' + '\n'.join(errors)


def test_each_of_the_four_files_yields_its_tests():
    """Each of the four files must actually yield its tests to the collector (a file that errors yields none)."""
    stdout, _, _ = _collect()
    for f in THE_FOUR:
        name = Path(f).name
        # a collected test line looks like "tests/test_xxx.py::test_name"
        collected = [line for line in stdout.splitlines() if line.startswith(f'tests/{name}::')]
        assert collected, f'{name} yielded no collected tests (collection error or empty file)'
