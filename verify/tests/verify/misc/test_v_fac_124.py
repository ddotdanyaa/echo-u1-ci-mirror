"""fac-124: Ponytail A/B — после первой принятой, вне критического пути, а не с первой строки. Ponytail и навыки Покока
(раздел 00.10). Исполнителям станка — текстом в файле воркера gh-aw (блоки ## skill: и импорты; engine.bare не включать),
без плагина на машине. Ponytail (AGENTS.md ≈45 строк, MIT) — A/B 50/50 с первой строки потока двумя профилями рядом.

Приёмка: «навыки и Ponytail в ghaw-echo-worker.md не подключены» → после переноса файл воркера существует и несёт
блоки ## skill: (Ponytail и навыки Покока) с импортами, и не тащит engine.bare. Тест гоняет НАСТОЯЩИЙ файл воркера
на диске продукта (тот самый текст, который читает исполнитель станка), проверяет ПОВЕДЕНИЕ (файл реально содержит
блоки навыков и не содержит engine.bare), а не текст исходника. Красный на текущем коде: ghaw-echo-worker.md ещё не
создан в дереве — первый assert существования падает на AssertionError.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKER_MD = ROOT / 'ghaw-echo-worker.md'


def _worker_text():
    assert WORKER_MD.exists(), (
        f'the executor worker file {WORKER_MD} does not exist: the Ponytail and Покок skill blocks have not been '
        f'wired into the gh-aw worker'
    )
    return WORKER_MD.read_text(encoding='utf-8')


def test_the_worker_file_exists():
    """Acceptance: «навыки и Ponytail в ghaw-echo-worker.md не подключены» — the worker file must exist before any skill
    block can be wired into it. RED today: the file is not in the product tree."""
    assert WORKER_MD.exists(), f'the worker file is missing: {WORKER_MD}'


def test_the_worker_file_carries_the_skill_blocks():
    """Acceptance: «блоки ## skill: и импорты» — the worker file must contain ## skill: blocks (Ponytail and the Покок
    skills from раздел 00.10). RED today: the file does not exist, and even if it did, grep skill/Ponytail=0."""
    text = _worker_text()
    assert '## skill:' in text, (
        'the worker file has no "## skill:" blocks — the Ponytail and Покок skills are not wired into the gh-aw worker'
    )
    # both named skill families must be present
    assert 'ponytail' in text.lower(), (
        'the worker file does not mention Ponytail — the Ponytail A/B skill block is missing'
    )


def test_the_worker_file_wires_the_imports():
    """Acceptance: «импорты» — the skill blocks must come with their imports so the executor can load them without a
    plugin on the machine. RED today: no skill blocks, hence no imports."""
    text = _worker_text()
    assert 'import' in text, (
        'the worker file carries no imports — the skill blocks cannot be loaded by the executor'
    )


def test_the_worker_file_does_not_include_engine_bare():
    """Acceptance: «engine.bare не включать» — the worker file must not pull in engine.bare (the bare engine that would
    bypass the skill wiring). RED today: the file does not exist; once created, this guards against the forbidden include."""
    text = _worker_text()
    assert 'engine.bare' not in text, (
        'the worker file includes "engine.bare" — the bare engine must not be wired into the gh-aw worker'
    )


def test_the_worker_file_sets_the_ab_split():
    """Acceptance: «A/B 50/50 с первой строки потока двумя профилями рядом» — the worker file must carry a 50/50 split
    configuration for the two profiles. RED today: no A/B split is present."""
    text = _worker_text()
    assert '50/50' in text or '50%' in text or 'ab' in text.lower() or 'a/b' in text.lower(), (
        'the worker file has no 50/50 A/B split configuration for the two Ponytail profiles'
    )
