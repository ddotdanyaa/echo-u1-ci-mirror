"""fac-172: Резерв машин под слияние Trunk и verify-rows: доля мест подбирается замером очереди, а не числом руками.

Приёмка (из формулировки строки): «доля мест подбирается замером очереди, а не числом руками». Воркфлоу trunk-ci.yml
обязан определять число параллельных осколков (max-parallel) замером глубины очереди (шаг/выражение, которое читает
очередь прогона — gh run list / gh api / счётчик ожидающих), а не статическим числом, вписанным руками. Красный сейчас:
в trunk-ci.yml стоит ``max-parallel: 20`` — число руками, ни одного шага замера очереди в воркфлоу нет.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / '.github' / 'workflows' / 'trunk-ci.yml'
AFTER_MERGE = ROOT / '.github' / 'workflows' / 'after-merge.yml'


def _workflow_text():
    assert WORKFLOW.exists(), f'trunk-ci workflow {WORKFLOW} does not exist'
    return WORKFLOW.read_text(encoding='utf-8')


def test_max_parallel_is_not_a_hand_number_literal():
    """Acceptance: «доля мест подбирается замером очереди, а не числом руками». The trunk-ci matrix must not carry a
    hardcoded ``max-parallel`` literal number — the share must come from a queue measurement. RED today: the workflow
    has the literal ``max-parallel: 20`` — a hand number, no queue measurement anywhere in the file."""
    text = _workflow_text()
    m = re.search(r'max-parallel:\s*(\d+)', text)
    assert not m, (
        f'the trunk-ci workflow sets max-parallel to a hand number ({m.group(1)}) — '
        f'the share of places must be picked by measuring the queue, not by a literal in the YAML'
    )


def test_the_workflow_has_a_step_that_measures_the_queue():
    """Acceptance: «доля мест подбирается замером очереди». The workflow must contain a real step (a run: block with a
    command that counts in-progress/queued runs — gh run list, gh api, or a script) that measures the queue depth.
    Words in comments do not count — the step must execute a measurement. RED today: no run: block measures the queue;
    the only numbers in the file are the hardcoded SPLITS and max-parallel."""
    text = _workflow_text()
    # a run block that actually calls gh/gh api to count runs in the queue
    run_blocks = re.findall(r'run:\s*\n((?:[ \t]+.*\n?)+)', text)
    measurement_patterns = [
        r'gh\s+run\s+list',
        r'gh\s+api',
        r'--status\s+in_progress',
        r'--status\s+queued',
        r'in_progress',
        r'queued',
        r'count.*run',
        r'run.*count',
    ]
    found = False
    for block in run_blocks:
        body = block.strip()
        if any(re.search(p, body, re.IGNORECASE) for p in measurement_patterns):
            found = True
            break
    assert found, (
        'the trunk-ci workflow has no run step that measures the queue (no gh run list / gh api / in_progress / queued '
        'count in any run block); the share of places is not picked by queue measurement'
    )


def test_the_reserve_is_shared_between_trunk_and_verify_rows():
    """Acceptance: «резерв машин под слияние Trunk и verify-rows». The concurrency arrangement must reserve slots for
    BOTH trunk-ci and after-merge/verify-rows — not let one workflow take the whole pool. RED today: trunk-ci claims
    max-parallel: 20 (the whole pool) and after-merge has no reserved share of its own; verify-rows can be starved."""
    text = _workflow_text()
    m = re.search(r'max-parallel:\s*(\d+)', text)
    assert not m, (
        f'trunk-ci claims max-parallel={m.group(1)} (the whole machine pool) with no reserve for verify-rows — '
        f'the after-merge workflow ({AFTER_MERGE}) has no share of its own'
    )
    # after-merge must also carry a concurrency share (a max-parallel or a concurrency group that limits its own slots)
    am_text = AFTER_MERGE.read_text(encoding='utf-8') if AFTER_MERGE.exists() else ''
    assert 'max-parallel' in am_text or 'concurrency' in am_text, (
        'the after-merge workflow has neither max-parallel nor concurrency — it cannot reserve a share of the pool '
        'for verify-rows, so trunk-ci can starve it'
    )
