"""U121: сравнение старой и новой сборки на одинаковых сценариях — медиана, хвостовые задержки, число ошибок, токены на один полезный ответ, процессор и память на N95. Не называть изменение ускорением, если метрики не улучшились.

Приёмка: «Прогнать speed.py --compare на двух сборках, добавить CPU и память N95 с ноутбука, таблица с паспортом (набор, профиль, n из N) — новая».

Тест гонит НАСТОЯЩИЙ ControlledMedia через ``tools.replay.speed.table`` (каждая сцена — ``stand.play()`` на инжектированных часах) и проверяет ПОВЕДЕНИЕ из приёмки:
1) у speed.py есть режим compare (функция ``compare``), который принимает две сборки (два набора семян/профилей) и возвращает таблицу «старая / новая» с дельтами по медианам, p90, violations, right/n;
2) таблица несёт паспорт: «набор» (какой корпус сценариев — FAMILIES), «профиль» (имя профиля: stand/phone), и «n из N» в смысле ``tools.harvest.passport`` — latency_proxy и latency_ref раздельно, у каждого свой n (не одно n на всё семейство);
3) в таблице есть колонки CPU и памяти N95 (загрузка процессора и память ноутбука), не только тайминги;
4) compare не называет изменение «ускорением», если метрики не улучшились (медиана final / p90 не уменьшились).

Красный: ни compare(), ни паспорта, ни CPU/памяти в speed.py нет — все assert'ы падают на AssertionError.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import speed as S                                          # noqa: E402


def test_speed_compare_runs_two_builds_and_emits_old_new_table():
    """'готово, когда': speed.py --compare на двух сборках.
    Функция ``S.compare`` должна принять две конфигурации (старая и новая), прогнать НАСТОЯЩИЕ сцены на каждой
    (через ``S.scene`` — настоящий stand.play) и вернуть таблицу с колонками «старая» и «новая» и дельтой
    по каждой метрике (медиана, p90, violations, right/n).
    Красный: ``S.compare`` не существует — assert на наличие функции падает."""
    old_seeds = list(range(3))
    new_seeds = list(range(3))

    assert hasattr(S, 'compare'), (
        'speed.py has no compare() function: "speed.py --compare на двух сборках" не реализовано'
    )
    result = S.compare(old_seeds, new_seeds)
    assert isinstance(result, dict), f'S.compare must return a dict, got {type(result)}'
    # the table must name both builds (старая / новая)
    keys = list(result.keys())
    assert any(k in keys for k in ('старая', 'old', 'новая', 'new', 'old_new', 'compare')), (
        f'the compare table must carry old/new columns, got keys {keys}'
    )
    # the table must include deltas (разница между новой и старой по каждой метрике)
    assert 'delta' in keys or 'дельта' in keys or 'diff' in keys, (
        f'the compare table must carry deltas between the two builds, got keys {keys}'
    )


def test_speed_table_carries_passport_dataset_profile_n_of_N():
    """'готово, когда': «таблица с паспортом (набор, профиль, n из N)».
    Результат ``S.table`` должен включать паспорт: «набор» (какой корпус сценариев, напр. 'money'..'article'),
    «профиль» (имя профиля, напр. 'stand'/'phone'), и «n из N» в смысле ``tools.harvest.passport`` — latency_proxy
    и latency_ref раздельно, у каждого свой n (не одно n на всё семейство, как сейчас ``n: len(mine)``).
    Красный: текущая таблица отдаёт только ``n`` (число семян в семействе), без «набор»/«профиль»/«n из N» с референсом."""
    seeds = list(range(3))
    rows, out = S.table(seeds)                       # настоящий ControlledMedia через S.scene -> stand.play
    family = 'money'
    m = out[family]
    # паспорт: «набор» — имя корпуса (FAMILIES)
    assert 'набор' in m or 'dataset' in m, (
        f'в таблице speed.py нет поля "набор"/"dataset" (какой корпус сценариев): ключи {sorted(m.keys())}'
    )
    # паспорт: «профиль» — имя профиля (stand/phone)
    assert 'профиль' in m or 'profile' in m, (
        f'в таблице speed.py нет поля "профиль"/"profile": ключи {sorted(m.keys())}'
    )
    # паспорт: «n из N» — как в harvest.passport: latency_proxy и latency_ref раздельно, у каждого свой n
    has_proxy_n = 'latency_proxy_n' in m or 'proxy_n' in m
    has_ref_n = 'latency_ref_n' in m or 'ref_n' in m
    assert has_proxy_n and has_ref_n, (
        f'в таблице speed.py нет "n из N" (latency_proxy_n и latency_ref_n раздельно, как в tools.harvest.passport): ключи {sorted(m.keys())}'
    )


def test_speed_table_includes_cpu_and_memory_n95_columns():
    """'готово, когда': «добавить CPU и память N95 с ноутбука».
    Таблица speed.py должна нести колонки загрузки процессора и памяти N95 (напр. 'cpu_n95', 'mem_n95', 'cpu', 'memory').
    Тайминги (медианы, p90) есть; CPU и память ноутбука — нет.
    Красный: в таблице только тайминги, CPU и память отсутствуют."""
    seeds = list(range(3))
    rows, out = S.table(seeds)                       # настоящий ControlledMedia через S.scene -> stand.play
    family = 'money'
    m = out[family]
    keys = set(m.keys())
    cpu_key = next((k for k in ('cpu', 'cpu_n95', 'CPU', 'cpu_load') if k in keys), None)
    mem_key = next((k for k in ('mem', 'memory', 'mem_n95', 'memory_n95') if k in keys), None)
    assert cpu_key is not None, (
        f'в таблице speed.py нет колонки CPU N95: ключи {sorted(keys)}'
    )
    assert mem_key is not None, (
        f'в таблице speed.py нет колонки памяти N95: ключи {sorted(keys)}'
    )


def test_speed_compare_does_not_call_it_speedup_unless_metrics_improved():
    """'готово, когда': «Не называть изменение ускорением, если метрики не улучшились».
    Режим compare должен возвращать вердикт «ускорение» (speedup) ТОЛЬКО если медианы финального времени (final)
    и p90 улучшились (уменьшились) в новой сборке относительно старой. Если хотя бы одна метрика не улучшилась —
    вердикт не «ускорение».
    Красный: compare не существует — assert на наличие функции падает."""
    assert hasattr(S, 'compare'), (
        'speed.py has no compare() function: cannot verify "не называть изменение ускорением, если метрики не улучшились"'
    )
    # two identical "builds" — metrics did NOT improve
    seeds = list(range(3))
    verdict = S.compare(seeds, seeds)
    assert isinstance(verdict, dict), f'S.compare must return a dict, got {type(verdict)}'
    # when nothing improved, speedup must be False (or absent), not True
    assert verdict.get('speedup') is not True and verdict.get('ускорение') is not True, (
        f'compare назвал изменение ускорением, хотя метрики не улучшились (два одинаковых прогона): {verdict}'
    )
