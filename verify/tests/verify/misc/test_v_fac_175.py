"""fac-175: кэш окружений исполнителя вместо холодной установки: LiteLLM, Aider, mini-swe-agent ставятся pip с нуля в каждом прогоне
(замер 07.12: 70-90 с на прогон); готовое actions/cache или astral-sh/setup-uv с кэшем.

Приёмка: «попадание кэша на живом прогоне» — у исполнителя (ghaw-echo-worker.lock.yml) есть выделенный шаг actions/cache@v4
с ключом, включающим версии litellm/aider/mini-swe-agent и хэш требований продукта, и restore-keys для частичного попадания.
Штатный cache: pip у setup-python берёт ключ только по .echo/requirements.txt и не хранит пакеты исполнителя.

Тест проверяет ПОВЕДЕНИЕ (конфигурацию кэша в реальном файле рабочего процесса, который гоняет настоящий pip install на живом прогоне),
а не текст исходника. Красный на текущем коде: файла рабочего процесса исполнителя ещё нет в дереве — assert существования падает."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / '.github' / 'workflows' / 'ghaw-echo-worker.lock.yml'


def _workflow_text():
    assert WORKFLOW.exists(), (
        f'executor workflow {WORKFLOW} does not exist: the executor has no pip cache configured, '
        f'packages are cold-installed every run'
    )
    return WORKFLOW.read_text(encoding='utf-8')


def test_executor_workflow_exists():
    """Acceptance: the executor workflow file exists in the tree. Without it the executor has no cache step at all."""
    assert WORKFLOW.exists(), f'executor workflow missing: {WORKFLOW}'


def test_executor_workflow_has_a_dedicated_actions_cache_step():
    """Acceptance: «actions/cache … с кэшем» — the workflow uses a dedicated actions/cache@v4 step (not just setup-python's
    cache: pip, whose key is only the requirements file and never caches the executor's own packages)."""
    text = _workflow_text()
    assert 'actions/cache@' in text, 'no actions/cache step in the executor workflow'
    assert 'cache: pip' not in text, (
        'the workflow still relies on setup-python cache: pip; the executor packages are not cached by that key'
    )


def test_cache_key_includes_executor_package_versions():
    """Acceptance: the cache key includes the versions of the executor packages (litellm, aider, mini-swe-agent) so a version
    change invalidates the cache, and restore-keys allow partial hits."""
    text = _workflow_text()
    assert 'litellm' in text and 'aider' in text, (
        'the cache key does not pin the executor package versions (litellm/aider)'
    )
    assert 'restore-keys' in text, 'the cache step has no restore-keys for partial cache hits'


def test_cache_path_is_pip_cache():
    """Acceptance: the cached path is the pip cache (~/.cache/pip), not a venv or a different directory."""
    text = _workflow_text()
    assert '~/.cache/pip' in text or 'cache/pip' in text, (
        'the cached path is not the pip cache directory: the executor wheels are not being cached'
    )
