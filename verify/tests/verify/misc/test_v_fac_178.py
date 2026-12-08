"""fac-178: Утечка карантина Trunk — итог осколка trunk-ci = итог загрузчика, загрузчик переводит падения из карантина в успех.

Строка: «Утечка карантина Trunk: итог осколка trunk-ci = итог загрузчика, загрузчик переводит падения из карантина в успех;
монитор доли падений считает ветки trunk-merge/, поэтому тест, сломанный плохим PR, становится «нестабильным» и пачка сливается».

Приёмка (из формулировки): итог осколка НЕ должен равняться итогу загрузчика, когда pytest упал. Загрузчик (trunk-io/analytics-uploader)
возвращает success, когда Trunk помещает падение в карантин — и осколок становится зелёным, хотя pytest красный. Осколок обязан
падать, когда pytest упал, независимо от исхода загрузчика.

Тест гонит НАСТОЯЩИЙ хост: извлекает реальный шаг «итог осколка» из .github/workflows/trunk-ci.yml и исполняет его bash с
контролируемыми исходами (T=pytest, U=uploader, TRUNK_ON). Проверяет ПОВЕДЕНИЕ (exit code шага), а не текст исходника.
Красный на текущем коде: при TRUNK_ON=true шаг выходит 0, когда U=success, даже если T=failure — assert на exit 1 падает.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / '.github' / 'workflows' / 'trunk-ci.yml'


def _shard_step_lines():
    """The real lines of the ``итог осколка`` step's run block from the workflow file (line-based, no regex backtrack)."""
    text = WORKFLOW.read_text(encoding='utf-8')
    lines = text.splitlines()
    in_step = False
    run_lines = []
    for i, line in enumerate(lines):
        if 'name: итог осколка' in line:
            in_step = True
        if in_step and line.strip().startswith('run:'):
            for j in range(i + 1, len(lines)):
                stripped = lines[j].strip()
                if not stripped:
                    continue
                if stripped.startswith('#'):
                    continue
                # stop at the next step or un-indented line
                if lines[j].startswith('  ') and not lines[j].startswith('      '):
                    break
                if stripped.startswith('- name:') or stripped.startswith('if:'):
                    break
                run_lines.append(stripped)
            break
    assert run_lines, 'the «итог осколка» step has no run lines in the workflow'
    return run_lines


def _run_shard_step(env):
    """Run the real bash lines of the «итог осколка» step with the given environment; return the exit code."""
    lines = _shard_step_lines()
    script = ' && '.join(lines)
    proc = subprocess.run(['bash', '-c', script], env={**os.environ, **env},
                          capture_output=True, text=True, timeout=10)
    return proc.returncode


def test_the_workflow_file_exists():
    """The trunk-ci workflow must exist for the shard step to be testable."""
    assert WORKFLOW.exists(), f'{WORKFLOW} does not exist'


def test_when_trunk_on_and_pytest_fails_the_shard_must_fail():
    """Acceptance: «итог осколка trunk-ci = итог загрузчика» — the LEAK. When TRUNK_ON=true and pytest fails (T=failure) but the
    uploader succeeds (U=success, because Trunk quarantined the failure), the shard MUST fail (exit 1). RED: the current step
    exits 0 — the uploader outcome masks the pytest failure and the quarantine leaks into a green shard."""
    rc = _run_shard_step({'T': 'failure', 'U': 'success', 'TRUNK_ON': 'true'})
    assert rc != 0, (
        f'the shard passed (exit 0) when pytest failed but the uploader succeeded — '
        f'the quarantine leaked: the uploader outcome overrode the pytest outcome'
    )


def test_when_trunk_on_and_both_fail_the_shard_fails():
    """Sanity: when both pytest and the uploader fail, the shard must fail regardless of TRUNK_ON."""
    rc = _run_shard_step({'T': 'failure', 'U': 'failure', 'TRUNK_ON': 'true'})
    assert rc != 0, f'the shard passed when both pytest and the uploader failed'


def test_when_trunk_off_pytest_failure_fails_the_shard():
    """Sanity: when TRUNK_ON is not true, the shard result follows pytest (the else branch already does this correctly)."""
    rc = _run_shard_step({'T': 'failure', 'U': 'success', 'TRUNK_ON': 'false'})
    assert rc != 0, f'the shard passed when TRUNK_ON=false and pytest failed'


def test_when_trunk_on_and_pytest_succeeds_the_shard_passes():
    """When pytest succeeds, the shard should pass (the uploader outcome must not break a green pytest)."""
    rc = _run_shard_step({'T': 'success', 'U': 'success', 'TRUNK_ON': 'true'})
    assert rc == 0, f'the shard failed when pytest succeeded and the uploader succeeded'
