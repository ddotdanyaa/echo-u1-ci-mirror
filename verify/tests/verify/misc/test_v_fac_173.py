"""fac-173: 4 теста не собираются в облачном зеркале (нет файлов: tests/scenario_common.py, tests/fixtures/harvest_scenes/scenes.json, cloud_context/bank/ext_why_c24.json, cloud_context/safe/review_cloud_patch.py): test_w3_scenes, test_u14_recall_rule, test_c24_ext_why, test_w9_safe_review.

Приёмка: четыре файла, без которых тесты не собираются, лежат в дереве (ПОВЕДЕНИЕ: файлы существуют и читаются, а не текст исходника). Красный сейчас: ни одного из четырёх файлов нет в дереве — любой assert упадёт на FileNotFoundError/пустом списке."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# the four files the cloud mirror lacks — the root cause the row names
MISSING = [
    'tests/scenario_common.py',
    'tests/fixtures/harvest_scenes/scenes.json',
    'cloud_context/bank/ext_why_c24.json',
    'cloud_context/safe/review_cloud_patch.py',
]

# the four tests that do not collect because of the missing files
THE_FOUR = [
    'tests/test_w3_scenes.py',
    'tests/test_u14_recall_rule.py',
    'tests/test_c24_ext_why.py',
    'tests/test_w9_safe_review.py',
]


def test_each_missing_file_exists_in_the_tree():
    """Acceptance: the four files the cloud mirror lacks exist in the tree. RED today: none of them exists."""
    absent = [f for f in MISSING if not (ROOT / f).exists()]
    assert not absent, f'{len(absent)} file(s) the row names are still absent from the tree: {absent}'


def test_each_missing_file_is_readable_and_non_empty():
    """Acceptance: the files are not only present but readable and non-empty (a zero-byte file does not fix collection)."""
    empty = []
    for f in MISSING:
        p = ROOT / f
        if not p.exists():
            empty.append(f'{f} (absent)')
            continue
        try:
            content = p.read_text(encoding='utf-8')
        except Exception as e:
            empty.append(f'{f} (unreadable: {e})')
            continue
        if not content.strip():
            empty.append(f'{f} (empty)')
    assert not empty, f'{len(empty)} file(s) are absent, unreadable or empty: {empty}'


def test_the_four_tests_collect_when_the_files_are_present():
    """Acceptance (the symptom the row describes): the four tests the row names collect without ERROR.
    This is the behaviour the cloud mirror must show. RED today: the four files are absent, so collection errors."""
    import subprocess
    import sys

    cmd = [sys.executable, '-m', 'pytest', '--collect-only', '-q'] + THE_FOUR
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    errors = [line for line in proc.stdout.splitlines() if line.startswith('ERROR ')]
    assert not errors, f'{len(errors)} collection error(s) in the four tests:\n' + '\n'.join(errors)
