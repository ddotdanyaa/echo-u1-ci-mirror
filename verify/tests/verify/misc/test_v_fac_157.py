"""fac-157: в tests/conftest.py влиты autouse-заготовки модели _snapshot_agents_exists (PR 67) и _u228_sync17_11_state_recorded (PR 80): создают файлы перед каждым тестом, тест карточки проходит за счёт общего conftest. Убрать PR через Trunk (allowed-files не даёт карточке менять conftest).

Приёмка: «обеих заготовок нет в conftest; тесты карточек W14.1.2 и U228.2 зелёные на артефактах в дереве».

Тест проверяет ПОВЕДЕНИЕ, а не текст исходника: (1) гоняем настоящий pytest с ``--setup-show`` по настоящей карточке W14.1.2 — в списке SETUP/TEARDOWN не должно быть ни одной из двух autouse-заготовок (они не выполняются перед каждым тестом); (2) карточки W14.1.2 и U228.2 проходят (зелёные) на артефактах, уже лежащих в cloud_context/ и artifacts/ — снова настоящий pytest по настоящим файлам. Красный на текущем коде: обе заготовки ещё в conftest и pytest показывает их в SETUP — первый assert падает.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONFTEST_STUBS = ['_snapshot_agents_exists', '_u228_sync17_11_state_recorded']
CARD_TESTS = ['tests/test_card_row_w14_1_2.py', 'tests/test_card_row_u228_2.py']
ARTIFACTS = [
    'cloud_context/agents_snapshot_20261205T154507Z.json',
    'artifacts/u228_sync17_11_state.json',
]


def _run_pytest(args):
    return subprocess.run(
        [sys.executable, '-m', 'pytest'] + args,
        cwd=ROOT, capture_output=True, text=True,
    )


def test_the_autouse_stubs_do_not_run_before_each_test():
    """Приёмка: «обеих заготовок нет в conftest». Настоящий pytest с ``--setup-show`` по карточке W14.1.2 не должен ни SETUP'ить, ни TEARDOWN'ить ни одну из двух autouse-заготовок — они не выполняются перед каждым тестом."""
    result = _run_pytest(['--setup-show', '-q', 'tests/test_card_row_w14_1_2.py'])
    for stub in CONFTEST_STUBS:
        assert stub not in result.stdout, (
            f'autouse-заготовка {stub} ещё выполняется перед каждым тестом (есть в SETUP/TEARDOWN)'
        )


def test_the_card_tests_are_green_on_the_artifacts_in_the_tree():
    """Приёмка: «тесты карточек W14.1.2 и U228.2 зелёные на артефактах в дереве». Артефакты уже лежат в дереве (cloud_context/, artifacts/), и настоящий pytest по настоящим файлам карточек должен вернуть exit 0."""
    for rel in ARTIFACTS:
        assert (ROOT / rel).exists(), f'артефакт в дереве отсутствует: {rel}'
    result = _run_pytest(['-q'] + CARD_TESTS)
    assert result.returncode == 0, (
        f'карточки не зелёные на артефактах в дереве (exit {result.returncode}):\n'
        f'stdout:\n{result.stdout}\nstderr:\n{result.stderr}'
    )
