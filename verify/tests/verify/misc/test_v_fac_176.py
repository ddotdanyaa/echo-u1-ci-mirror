"""fac-176: срез контекста Aider — файлы карточки в бюджете (cf7a7ef, отбор по именам теста, ast). Приёмка — живой замер на пачке:
доля готовых правок при прежнем контексте >90 КБ (было 4 из 13 за сутки 07.12) и токены на запрос.

Тест гонит НАСТОЯЩИЙ замер размеров файлов продукта на диске (живой замер, не текст исходника) и НАСТОЯЩУЮ таблицу
разбиения (tools/split_controlled_media_table.json) с реальным ast-разбором controlled_media.py, и проверяет ПОВЕДЕНИЕ
из приёмки: (1) каждый файл модуля контроллера (cm_*.py и controlled_media.py) укладывается в бюджет контекста 90 КБ;
(2) методы, которые таблица разбиения отдаёт миксинам, действительно покинули controlled_media.py — срез завершён.
Красный сейчас: cm_kind.py (255 КБ) и controlled_media.py (172 КБ) выше бюджета, и 42 метода, назначенных миксинам,
ещё не покинули controlled_media.py.
"""
import ast
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

# the real split table — the host's own description of where each method belongs
TABLE = json.loads((ROOT / 'tools' / 'split_controlled_media_table.json').read_text(encoding='utf-8'))
CM_FILES = ['cm_base', 'cm_kind', 'cm_question', 'cm_answer', 'cm_portion',
            'cm_timers', 'cm_speech', 'cm_memory', 'cm_route', 'cm_probes']
BUDGET = 90 * 1024  # 90 КБ — прежний контекст, в который файлы карточки обязаны влезать


def _file_bytes(path):
    return Path(path).stat().st_size


def _module_files():
    pkg = ROOT / 'echo_sync'
    files = [pkg / 'controlled_media.py']
    files += [pkg / f'{name}.py' for name in CM_FILES]
    return [f for f in files if f.exists()]


def _methods_in_class(path, class_name='ControlledMedia'):
    """The names of the methods defined in the body of ``class_name`` in ``path`` (real ast, not text matching)."""
    tree = ast.parse(Path(path).read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return {n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    return set()


def test_every_context_file_is_within_the_90kb_budget():
    """Acceptance: «доля готовых правок при прежнем контексте >90 КБ = 1.0» — every file the card's edit needs in context
    (the split modules cm_*.py and the controller controlled_media.py) is at most 90 КБ on disk. RED today: cm_kind.py is
    255 КБ and controlled_media.py is 172 КБ — the fraction of files within budget is 9/11, not 1.0."""
    over = [(f.name, _file_bytes(f)) for f in _module_files() if _file_bytes(f) > BUDGET]
    assert not over, (
        f'{len(over)} file(s) exceed the 90 КБ context budget ({BUDGET} bytes): '
        f'{[(n, f"{s/1024:.0f} КБ") for n, s in over]} — the context slice has not brought them within budget'
    )


def test_the_fraction_of_files_within_budget_is_one():
    """Acceptance, as the fraction named in the row («было 4 из 13»): the share of context files within the 90 КБ budget must be 1.0.
    RED today: 9 of 11 are within budget (0.82), the two giants (cm_kind, controlled_media) are still over."""
    files = _module_files()
    within = sum(1 for f in files if _file_bytes(f) <= BUDGET)
    fraction = within / max(1, len(files))
    assert fraction == 1.0, (
        f'the fraction of context files within the 90 КБ budget is {fraction} ({within}/{len(files)}), not 1.0: '
        f'{[(f.name, f"{_file_bytes(f)/1024:.0f} КБ") for f in files if _file_bytes(f) > BUDGET]}'
    )


def test_methods_assigned_to_mixins_have_left_controlled_media():
    """Acceptance: «срез контекста … отбор по именам теста, ast». The real split table (tools/split_controlled_media_table.json)
    assigns each method to a family mixin. An ast-parse of controlled_media.py must show NONE of those methods still defined
    there — the slice moved them to the mixins. RED today: 42 methods the table assigns to cm_kind/cm_question/… are still
    defined in controlled_media.py."""
    assigned = TABLE['methods']
    still_there = _methods_in_class(ROOT / 'echo_sync' / 'controlled_media.py')
    not_moved = sorted(set(assigned.keys()) & still_there)
    assert not not_moved, (
        f'{len(not_moved)} methods the split table assigns to the mixins are still defined in controlled_media.py — '
        f'the context slice is incomplete: {not_moved[:8]}'
    )
    # every assigned method must exist in the mixin module the table names
    for name, module in assigned.items():
        path = ROOT / 'echo_sync' / f'{module}.py'
        assert path.exists(), f'the table assigns {name!r} to {module}.py but that file does not exist'
        present = _methods_in_class(path, class_name=module[3:].capitalize() + 'Mixin')
        assert name in present, (
            f'the table assigns {name!r} to {module}.py but it is not in the mixin class there — the slice lost it'
        )


def test_no_mixin_module_exceeds_the_budget():
    """Acceptance: the per-family mixin files (cm_*.py) that the split table writes must each fit the 90 КБ context budget —
    a method that lands in an over-budget mixin does not help the slice. RED today: cm_kind.py (255 КБ) holds 273 methods."""
    pkg = ROOT / 'echo_sync'
    over = []
    for module in set(TABLE['methods'].values()):
        path = pkg / f'{module}.py'
        if path.exists() and _file_bytes(path) > BUDGET:
            over.append((path.name, _file_bytes(path)))
    assert not over, (
        f'{len(over)} mixin module(s) exceed the 90 КБ context budget: '
        f'{[(n, f"{s/1024:.0f} КБ") for n, s in over]} — the methods moved there are still out of budget'
    )
