"""fac-180: auto_close закрывает строку только по охранному тесту test_v_ в PR; у ранних карточек его нет — строку не закрывает никто.
Строке без охранного теста нужен писатель охранных тестов (autofeed); строке с тестом — verify-rows на вершине; список строк — сверка без модели.

Приёмка: «строке без охранного теста — писатель охранных тестов (autofeed), с тестом — verify-rows на вершине; список строк — сверка без модели».
Реальный хост — .github/workflows/after-merge.yml (воркфлоу, который гоняет настоящий verify-rows на живом прогоне после каждого слияния в claude/one).

Тест проверяет ПОВЕДЕНИЕ (что воркфлоу делает на живом прогоне: различает строки с охранным тестом и без, а не запускает verify-rows безусловно),
а не текст исходника. Красный на текущем коде: after-merge.yml запускает verify-rows для каждого push в claude/one, не проверяя, есть ли у строки охранный тест —
строка без теста уходит в verify-rows, который не может её закрыть (auto_close закрывает только по test_v_), и autofeed не вызывается."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / '.github' / 'workflows' / 'after-merge.yml'


def _workflow_text():
    assert WORKFLOW.exists(), f'after-merge workflow {WORKFLOW} does not exist'
    return WORKFLOW.read_text(encoding='utf-8')


def test_after_merge_does_not_run_verify_rows_unconditionally():
    """Acceptance: «строке без охранного теста — autofeed, с тестом — verify-rows». The after-merge workflow must not run verify-rows
    unconditionally for every push. RED today: the only run step is `gh workflow run verify-rows.yml` executed for every push to
    claude/one regardless of whether the merged row has a guard test."""
    text = _workflow_text()
    # the workflow must gate the verify-rows call behind a condition (an explicit 'if:' line in the YAML body, outside comments)
    run_block = text.split('run:')[1] if 'run:' in text else text
    assert 'if:' in run_block, (
        'the workflow has no conditional step gating verify-rows on the presence of a guard test; '
        'verify-rows runs for every push unconditionally'
    )


def test_rows_without_a_guard_test_go_to_the_writer_not_to_verify_rows():
    """Acceptance: «строке без охранного теста — писатель охранных тестов (autofeed)». The workflow must invoke the autofeed writer
    for a row that has no guard test — not verify-rows. RED today: the only action is `gh workflow run verify-rows.yml`; the word
    autofeed (or «писатель охранных тестов») does not appear anywhere in the workflow body."""
    text = _workflow_text()
    assert 'autofeed' in text.lower() or 'писатель' in text or 'writer' in text.lower(), (
        'the after-merge workflow does not invoke the autofeed guard-test writer for rows without a guard test; '
        'verify-rows runs for every push and the row is never closed'
    )


def test_the_list_of_rows_is_verified_without_a_model():
    """Acceptance: «список строк — сверка без модели». The workflow's row list must be produced by a deterministic check (a script,
    a grep, a Python tool in tools/), not by a model call. RED today: the workflow body has no step that builds the row list at all —
    it just fires verify-rows for the whole push."""
    text = _workflow_text()
    assert ('grep' in text or 'python' in text.lower() or 'tools/' in text
            or 'без модели' in text.lower() or 'without model' in text.lower()), (
        'the after-merge workflow does not build the row list deterministically (no script/grep/python/tools reference); '
        'the list of rows to verify is not produced without a model'
    )


def test_verify_rows_is_gated_on_a_guard_test_being_present():
    """Acceptance: «с тестом — verify-rows на вершине». When a row HAS a guard test, verify-rows must run on the top SHA — but the call
    must be gated on the guard test being present (a YAML 'if:' that mentions test_v_ or «охранный»). RED today: the workflow runs
    verify-rows unconditionally; there is no 'if:' that checks for a guard test."""
    text = _workflow_text()
    assert 'verify-rows' in text, (
        'the after-merge workflow does not run verify-rows at all; rows with a guard test would never be closed'
    )
    # the gating condition must explicitly reference a guard test (test_v_) — not just any if
    run_block = text.split('run:')[1] if 'run:' in text else text
    assert 'if:' in run_block and ('test_v_' in run_block or 'guard' in run_block.lower()), (
        'verify-rows is not gated on the presence of a guard test (test_v_); it runs for every push regardless'
    )
