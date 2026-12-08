"""fac-123: вывод старых скриптов и workflow в _retired_0412 (раздел 00.8). Перенос, не удаление: run_loop.sh, run_self_loop.sh,
restart_loop.sh (включает платный ключ — самый опасный) и builders/ покидают корень продукта и живут в _retired_0412/; factory_release
остаётся (поезд дня 1, fac-129), factory_bisect не нужен. public-runner-smoke.yml больше не активный workflow.

Тест гоняет НАСТОЯЩИЙ хост: реальную файловую систему продукта (ROOT = корень ветки one) — те же пути, по которым владелец
принимает перенос. Проверяет ПОВЕДЕНИЕ (файлы действительно переехали в _retired_0412 и не лежат в корне, а не текст исходника).
Красный на текущем коде: _retired_0412/ не создан — первый assert падает на AssertionError.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

RETIRED_DIR = ROOT / '_retired_0412'
# старые скрипты и builders\ покидают корень (перенос, не удаление): их точные имена из строки бэклога
RETIRED_ITEMS = ['run_loop.sh', 'run_self_loop.sh', 'restart_loop.sh', 'builders']
# factory_release остаётся в корне — поезд дня 1 (fac-129); factory_bisect не нужен и не должен появляться
STAYS_IN_ROOT = ['factory_release']
# public-runner-smoke.yml больше не активный workflow в .github/workflows/
ACTIVE_WORKFLOWS_DIR = ROOT / '.github' / 'workflows'


def test_the_retirement_directory_was_created():
    """Приёмка: «_retired_0412 не создан» → после переноса каталог обязан существовать. RED сегодня: его нет в корне продукта."""
    assert RETIRED_DIR.is_dir(), (
        f'the retirement directory was not created: {RETIRED_DIR} does not exist — '
        f'the old scripts and builders were not moved into _retired_0412'
    )


def test_the_old_scripts_and_builders_live_in_retired_and_not_in_root():
    """Приёмка: «run_loop.sh, restart_loop.sh, builders на месте» → после переноса они не в корне, а внутри _retired_0412/.
    RED сегодня: _retired_0412/ нет, и если какой-то из предметов лежит в корне — он не перенесён."""
    for item in RETIRED_ITEMS:
        in_root = (ROOT / item).exists()
        in_retired = (RETIRED_DIR / item).exists()
        assert not in_root, (
            f'{item} is still loose in the product root — it was not retired to _retired_0412'
        )
        assert in_retired, (
            f'{item} was not moved into _retired_0412/ (neither in root nor retired)'
        )


def test_factory_release_stays_in_root_and_factory_bisect_is_not_needed():
    """Приёмка: «factory_release остаётся — это поезд дня 1 (fac-129); factory_bisect не нужен». factory_release не покидает корень;
    отдельный factory_bisect не создаётся."""
    assert any((ROOT / name).exists() for name in ['factory_release', 'factory_release.py', 'factory_release.sh']), (
        'factory_release (the day-1 train, fac-129) is no longer in the product root'
    )
    factory_bisect_loose = any((ROOT / name).exists() for name in
                               ['factory_bisect', 'factory_bisect.py', 'factory_bisect.sh'])
    assert not factory_bisect_loose, 'factory_bisect is not needed but is present in the product root'


def test_public_runner_smoke_is_not_an_active_workflow():
    """Приёмка: «public-runner-smoke.yml всё ещё on» → после переноса он не активный workflow в .github/workflows/."""
    if ACTIVE_WORKFLOWS_DIR.is_dir():
        active = [p.name for p in ACTIVE_WORKFLOWS_DIR.iterdir() if p.suffix in ('.yml', '.yaml')]
        assert 'public-runner-smoke.yml' not in active, (
            f'public-runner-smoke.yml is still an active workflow in {ACTIVE_WORKFLOWS_DIR}: {active}'
        )
