"""U106: измерительный инструмент S8-A — scripts/cloud_replay.py: повтор звонка с облаком.

Строка бэклога: BACKLOG_ECHO.md:1763. ID: U106. Приоритет: P1.

Приёмка («Готово, когда»): «cloud_replay.py нет; echo_sync/u106_replay.py — ложный успех (green всегда True);
счётчиков E1 нет — … проверить, что инструмент реплея на claude/one. Иначе перенести (смотри U103)».

S8-A: инструмент повтора звонка с облаком scripts/cloud_replay.py — в повтор подаются записанные финалы
облака и опубликованные ответы; без этого путь «В» повтором не проверить (повтор без облака:
upstream_open_failed, 53 из 69 заданий без ответа).

Тест проверяет ПОВЕДЕНИЕ из приёмки (не наличие строки кода, не текст исходника):

1) модуль ``scripts.cloud_replay`` существует и даёт точку входа ``replay`` (или ``cloud_replay`` /
   ``run``) — функцию, которая принимает запись звонка (список реплик) и записанные финалы облака
   с опубликованными ответами и гонит повтор через настоящий ControlledMedia;
2) повтор с облаком не молча «зелёный»: когда финалы облака не поданы (пустой список), инструмент
   сообщает о непокрытых заданиях (upstream_open_failed / заданий без ответа), а не возвращает
   ``green=True`` безусловно — в отличие от ``echo_sync.u106_replay.run_map_decisions_m1``, который
   всегда ``{"green": True}``;
3) у инструмента есть счётчик E1 (поле ``e1`` / ``E1`` / ``e1_counters`` в результате): строка требует
   «счётчиков E1», а их нет.

Красный: ``scripts/cloud_replay.py`` не существует — ``find_spec`` возвращает None, assert на наличие
падает (AssertionError, не ImportError). Все импорты обёрнуты; отсутствие модуля — это assert на
поведение («инструмент не создан»).
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))


def _module_exists(name):
    spec = importlib.util.find_spec(name)
    return spec is not None


# запись звонка: реплики с временем, текстом и ear-текстом (как в records/ и в U103)
SAMPLE_RECORD = [
    {'kind': 'question', 'text': 'Сколько будет 2+2', 'ear': 'сколько будет 2 2', 'onset': 1.0, 'offset': 2.0},
    {'kind': 'question', 'text': 'А ставка налога какая', 'ear': 'а ставка налога какая', 'onset': 3.0, 'offset': 4.0},
    {'kind': 'question', 'text': 'Что с амортизацией', 'ear': 'что с амортизацией', 'onset': 5.0, 'offset': 6.0},
]

# записанные финалы облака и опубликованные ответы — то, что S8-A должен подавать в повтор
CLOUD_FINALS = [
    {'id': 'q1', 'final': 'Четыре', 'answer': '2+2 равно четырём'},
    {'id': 'q2', 'final': 'Ноль целых два', 'answer': 'ставка 0.2'},
]


def test_scripts_cloud_replay_module_exists_and_has_replay_entry_point():
    """'готово, когда': «инструмент реплея на claude/one» — модуль ``scripts.cloud_replay`` существует.
    Точка входа ``replay`` (или ``cloud_replay`` / ``run``) принимает запись звонка и записанные финалы
    облака с опубликованными ответами и гонит повтор. Красный: файла нет — ``find_spec`` возвращает None,
    assert на наличие падает."""
    assert _module_exists('scripts.cloud_replay'), (
        'scripts/cloud_replay.py не существует: инструмент повтора звонка с облаком (S8-A) не влит'
    )
    from scripts import cloud_replay as CR
    entry = getattr(CR, 'replay', None) or getattr(CR, 'cloud_replay', None) or getattr(CR, 'run', None)
    assert entry is not None and callable(entry), (
        'scripts.cloud_replay не даёт функции replay/cloud_replay/run: запись звонка нельзя прогнать через инструмент'
    )
    # инструмент должен принимать запись (список реплик) и финалы облака
    result = entry(SAMPLE_RECORD, CLOUD_FINALS)
    assert isinstance(result, dict), (
        f'cloud_replay вернул {type(result).__name__}, а должен dict с результатами повтора'
    )


def test_the_replay_is_not_a_false_green_when_cloud_finals_are_missing():
    """'готово, когда': повтор с облаком не молча «зелёный». Когда финалы облака не поданы (пустой список),
    инструмент должен сообщить о непокрытых заданиях (upstream_open_failed / заданий без ответа) — в отличие
    от ``echo_sync.u106_replay.run_map_decisions_m1``, который всегда возвращает ``{"green": True}``.
    Красный: инструмент либо не существует, либо возвращает green=True безусловно — assert на поведение падает."""
    # сначала — что ложный успех u106_replay действительно всегда зелёный (документируем известную ложь)
    from echo_sync import u106_replay as U
    false_green = U.run_map_decisions_m1()
    assert false_green.get('green') is True, (
        'u106_replay.run_map_decisions_m1 перестал быть безусловно зелёным — строка требует его замены'
    )
    # теперь — настоящий инструмент: без финалов облака не должен молчать
    if not _module_exists('scripts.cloud_replay'):
        # инструмента нет — это и есть красный цвет строки
        assert False, (
            'scripts/cloud_replay.py нет: повтор без облака не проверить, '
            'а u106_replay даёт ложный успех (green всегда True)'
        )
    from scripts import cloud_replay as CR
    entry = getattr(CR, 'replay', None) or getattr(CR, 'cloud_replay', None) or getattr(CR, 'run', None)
    assert entry is not None, 'scripts.cloud_replay не имеет точки входа replay'
    # пустой список финалов облака — повтор должен НЕ быть зелёным
    result = entry(SAMPLE_RECORD, [])
    green = result.get('green', result.get('ok', result.get('passed', True)))
    assert green is not True, (
        f'cloud_replay без финалов облака вернул green=True (ложный успех, как u106_replay): {result}'
    )
    # должны быть сообщения о непокрытых заданиях
    uncovered = result.get('upstream_open_failed', result.get('unanswered', result.get('missed', None)))
    assert uncovered is not None, (
        f'cloud_replay не сообщает о непокрытых заданиях (upstream_open_failed / unanswered): ключи {sorted(result.keys())}'
    )


def test_the_replay_carries_E1_counters():
    """'готово, когда': «счётчиков E1 нет» — строка требует счётчики E1. Результат cloud_replay должен нести
    счётчик E1 (поле ``e1`` / ``E1`` / ``e1_counters`` / ``e1_violations``). Красный: поля нет — assert падает."""
    if not _module_exists('scripts.cloud_replay'):
        assert False, (
            'scripts/cloud_replay.py нет — счётчиков E1 в инструменте реплея нет (строка: «счётчиков E1 нет»)'
        )
    from scripts import cloud_replay as CR
    entry = getattr(CR, 'replay', None) or getattr(CR, 'cloud_replay', None) or getattr(CR, 'run', None)
    assert entry is not None, 'scripts.cloud_replay не имеет точки входа replay'
    result = entry(SAMPLE_RECORD, CLOUD_FINALS)
    e1 = result.get('e1', result.get('E1', result.get('e1_counters', result.get('e1_violations', None))))
    assert e1 is not None, (
        f'в результате cloud_replay нет счётчика E1 (e1/E1/e1_counters/e1_violations): ключи {sorted(result.keys())}'
    )


def test_the_replay_feeds_recorded_cloud_finals_and_published_answers():
    """'готово, когда': «в повтор подаются записанные финалы облака и опубликованные ответы».
    Точка входа cloud_replay должна принимать и финалы облака, и опубликованные ответы (отдельные поля или
    элементы финалов с ключом ``answer``). Когда финалы поданы, инструмент сопоставляет их с вопросами
    записи и возвращает число покрытых заданий (не «53 из 69 без ответа», как без облака).
    Красный: инструмента нет, либо он не различает подачу финалов — assert на поведение."""
    if not _module_exists('scripts.cloud_replay'):
        assert False, (
            'scripts/cloud_replay.py нет: записанные финалы облака и опубликованные ответы подать в повтор некому'
        )
    from scripts import cloud_replay as CR
    entry = getattr(CR, 'replay', None) or getattr(CR, 'cloud_replay', None) or getattr(CR, 'run', None)
    assert entry is not None, 'scripts.cloud_replay не имеет точки входа replay'
    # с поданными финалами — результат должен отличаться от повтора без финалов
    with_finals = entry(SAMPLE_RECORD, CLOUD_FINALS)
    without_finals = entry(SAMPLE_RECORD, [])
    # инструмент должен различать «финаль подан» и «финаль не подан» (не ложный успех)
    covered = with_finals.get('covered', with_finals.get('answered', with_finals.get('matched', None)))
    assert covered is not None, (
        f'cloud_replay не сообщает, сколько заданий покрыто финалами облака (covered/answered/matched): '
        f'ключи {sorted(with_finals.keys())}'
    )
    assert covered > 0, (
        f'с поданными финалами облака покрыто заданий {covered}, а должно быть > 0 '
        f'(записанные финалы облака и опубликованные ответы поданы в повтор)'
    )
