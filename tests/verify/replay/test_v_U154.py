"""U154: сводный тест «механики не ломают друг друга»: попарное включение функций реестра.

Строка бэклога: BACKLOG_ECHO.md:1811. ID: U154. Приоритет: P1.

Приёмка («Готово, когда»): «Матрица попарного включения функций реестра на реплее, конфликты 0 или
по строке — новая (14.11, из разбора всех сообщений владельца)».

Состояние: «Матрица 96×96 по включённым функциям на реплее; конфликтов 0 или каждый записан строкой».

Тест гонит НАСТОЯЩИЙ стенд (``tools.replay.stand.run`` — настоящий ControlledMedia, NativeMediaSocket,
ShadowEar, FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ из приёмки:

1) у стенда есть точка входа ``pairwise_matrix`` (или ``matrix``): функция принимает список ключей
   функций реестра и длину прогона, попарно включает каждую пару на прогоне реплея (настоящий
   ``stand.run``) и возвращает матрицу dict: ключ — кортеж пары (a, b), значение — dict
   {'conflicts': int, 'rows': list}; каждая строка в rows — кортеж (код, время, текст), как в
   ``out.violations``;
2) матрица покрывает ВСЕ неупорядоченные пары из списка (n*(n-1)//2 записей), не только часть;
3) для каждой пары: если конфликты есть (conflicts > 0), каждый записан строкой в rows
   (len(rows) == conflicts, ни один не потерян); если конфликтов 0 — rows пуст. Прогон стенда для
   пары не падает исключением (конфликты идут строками в violations, не исключением).

Красный: ни ``pairwise_matrix``, ни ``matrix`` в модуле стенда нет — ``hasattr`` ложь. Ручное
попарное включение через ``S.run(profile=...)`` гонит настоящий ControlledMedia, но не даёт
матрицы с подсчитанными конфликтами по каждой паре — поведение «матрица попарного включения
функций реестра на реплее» не реализовано. Все assert'ы падают на AssertionError.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                          # noqa: E402
from echo_sync.settings import FEATURE_FLAGS                                # noqa: E402


# Ключи функций реестра, которые _attach стенда реально применяет к контроллеру
# (см. Stand._attach: two_witnesses, fast_private, stop_in_flight, turn_mark,
#  cloud_form, ear_lookup, gate_text + fast_text, local_ear, prompt_tempo,
#  ear_release, quick_math — из profile_of).
REGISTRY_FUNCTION_KEYS = [
    'two_witnesses', 'fast_private', 'stop_in_flight', 'turn_mark',
    'cloud_form', 'ear_lookup', 'gate_text', 'fast_text', 'local_ear',
    'prompt_tempo', 'ear_release', 'quick_math',
]


def _on_value(key):
    """Значение «включено» для ключа реестра: 'on' для строковых флагов, True для bool."""
    default = FEATURE_FLAGS.get(key)
    if isinstance(default, bool):
        return True
    return 'on'


def _run_pair(a, b, seed=0, length=10.0):
    """Прогнать настоящий стенд с парой функций реестра, включённых вместе.
    Возвращает (out, violations_list) или (None, exc_string) при падении."""
    profile = {**S.profile_of(seed), a: _on_value(a), b: _on_value(b)}
    try:
        out = S.run(seed, length=length, profile=profile)
        return out, out.violations
    except Exception as e:
        return None, f'{type(e).__name__}: {e}'
    finally:
        try:
            if out is not None and hasattr(out, 'close'):
                out.close()
        except Exception:
            pass


def test_the_stand_has_a_pairwise_matrix_entry_point():
    """'готово, когда': у стенда есть точка входа ``pairwise_matrix`` (или ``matrix``).
    Функция принимает список ключей функций реестра и длину прогона, попарно включает каждую
    пару на НАСТОЯЩЕМ стенде (stand.run — ControlledMedia) и возвращает матрицу dict:
    ключ — кортеж пары (a, b), значение — {'conflicts': int, 'rows': list}.
    Красный: такой функции в модуле стенда нет — ``hasattr(S, 'pairwise_matrix')`` и
    ``hasattr(S, 'matrix')`` ложь; assert на поведение падает."""
    # сначала покажем, что настоящий стенд гонится с парой функций реестра (поведение)
    out, violations = _run_pair('two_witnesses', 'fast_private')
    assert out is not None, (
        f'настоящий стенд упал при включении пары two_witnesses+fast_private: {violations}'
    )
    assert isinstance(violations, list), (
        f'violations должна быть списком (строки конфликтов), получено {type(violations).__name__}'
    )
    # теперь — что матрица попарного включения существует как точка входа стенда
    assert hasattr(S, 'pairwise_matrix') or hasattr(S, 'matrix'), (
        'tools.replay.stand не имеет pairwise_matrix/matrix: матрица попарного включения функций '
        'реестра на реплее не реализована'
    )
    fn = getattr(S, 'pairwise_matrix', None) or getattr(S, 'matrix', None)
    keys = REGISTRY_FUNCTION_KEYS[:4]
    result = fn(keys, length=10.0)
    assert isinstance(result, dict), (
        f'pairwise_matrix должна вернуть dict (пара -> {{conflicts, rows}}), получено {type(result).__name__}'
    )
    for pair, entry in result.items():
        assert isinstance(entry, dict), (
            f'запись матрицы для пары {pair} должна быть dict, получено {type(entry).__name__}'
        )
        assert 'conflicts' in entry and isinstance(entry['conflicts'], int), (
            f'запись матрицы для пары {pair} должна иметь int "conflicts", ключи {sorted(entry.keys())}'
        )
        assert 'rows' in entry and isinstance(entry['rows'], list), (
            f'запись матрицы для пары {pair} должна иметь list "rows", ключи {sorted(entry.keys())}'
        )


def test_pairwise_matrix_covers_all_pairs():
    """'готово, когда': матрица покрывает ВСЕ неупорядоченные пары из списка ключей.
    Число записей матрицы = n*(n-1)//2 (каждая пара ровно один раз). Прогон стенда для каждой
    пары — настоящий ControlledMedia. Красный: функция не существует (assert на наличие падает)
    либо матрица возвращает не все пары."""
    # поведение: настоящий стенд гонится с несколькими парами (не падает исключением)
    keys = REGISTRY_FUNCTION_KEYS[:6]
    crashed = []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            out, v = _run_pair(a, b, seed=1)
            if out is None:
                crashed.append((a, b, v))
    assert not crashed, (
        f'настоящий стенд упал при попарном включении (конфликты должны быть строками, не исключениями): {crashed[:3]}'
    )
    # матрица: должна существовать и покрывать все пары
    assert hasattr(S, 'pairwise_matrix') or hasattr(S, 'matrix'), (
        'tools.replay.stand не имеет pairwise_matrix/matrix: нельзя проверить покрытие всех пар'
    )
    fn = getattr(S, 'pairwise_matrix', None) or getattr(S, 'matrix', None)
    result = fn(keys, length=10.0)
    expected_pairs = set()
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            expected_pairs.add((a, b))
    result_pairs = set(result.keys())
    missing = expected_pairs - result_pairs
    assert not missing, (
        f'матрица попарного включения не покрывает все пары: отсутствуют {sorted(missing)[:5]}'
    )
    assert len(result) == len(expected_pairs), (
        f'число записей матрицы {len(result)} != число пар {len(expected_pairs)}'
    )


def test_pairwise_conflicts_are_zero_or_each_recorded_as_a_row():
    """'готово, когда': для каждой пары конфликты либо 0, либо каждый записан строкой.
    Если conflicts > 0, то len(rows) == conflicts (ни один конфликт не потерян).
    Если conflicts == 0, то rows пуст. Прогон стенда для пары не падает исключением.
    Красный: функция не существует (assert на наличие падает) либо для какой-то пары конфликты
    не равны 0 и при этом не все записаны строками (len(rows) != conflicts)."""
    # поведение: настоящий стенд с парой — violations либо пуст, либо каждая строка — кортеж
    out, violations = _run_pair('stop_in_flight', 'turn_mark', seed=2)
    assert out is not None, (
        f'настоящий стенд упал при включении пары stop_in_flight+turn_mark: {violations}'
    )
    assert isinstance(violations, list), (
        f'violations должна быть списком строк, получено {type(violations).__name__}'
    )
    for row in violations:
        assert isinstance(row, (tuple, list)) and len(row) >= 2, (
            f'строка нарушения должна быть кортежем (код, время, текст...), получено {row!r}'
        )
    # матрица: должна существовать и правильно считать конфликты
    assert hasattr(S, 'pairwise_matrix') or hasattr(S, 'matrix'), (
        'tools.replay.stand не имеет pairwise_matrix/matrix: нельзя проверить конфликты по парам'
    )
    fn = getattr(S, 'pairwise_matrix', None) or getattr(S, 'matrix', None)
    keys = REGISTRY_FUNCTION_KEYS[:6]
    result = fn(keys, length=10.0)
    bad = []
    for pair, entry in result.items():
        conflicts = entry.get('conflicts', 0)
        rows = entry.get('rows', [])
        if conflicts == 0:
            if rows:
                bad.append((pair, f'conflicts=0, но rows не пуст: {rows[:2]}'))
        else:
            if len(rows) != conflicts:
                bad.append((pair, f'conflicts={conflicts}, но строк {len(rows)} (потеряны конфликты)'))
    assert not bad, (
        f'конфликты при попарном включении не все записаны строками: {bad[:3]}'
    )
