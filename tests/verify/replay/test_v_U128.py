"""U128: стенд настоящего звука из записей звонков — сцены владельца из слов его лекций.

Строка бэклога: «Стенд настоящего звука из записей звонков (решение владельца 13.11 21:00: тесты настоящим звуком,
слова из записей составлять в новые фразы)». Закрывает P0.

Приёмка («Готово, когда»): «Влить стенд настоящего звука (tools.replay.real_sound.py, lecture_scenes.py), тест через
ControlledMedia, калибровка ≥80 %»; «каталог сценариев по сценам владельца (вопрос под руку, перебивание, повтор
последнего слова, поправка числа, быстрые вопросы, смена темы, молчание)»; «отчёт по номерам функций реестра на
двух сборках».

Тест гонит НАСТОЯЩИЙ ControlledMedia (через ``tools.replay.stand.run`` — тот же стенд, что и остальные реплей-тесты)
и проверяет ПОВЕДЕНИЕ из приёмки:

1) ``tools.replay.real_sound.py`` существует и даёт ``SoundStand`` с методом ``run_sound``: стенд настоящего звука,
   который принимает запись (список реплик с их временем и текстом, как в настоящем звонке) и гонит её через
   настоящий ControlledMedia — не синтетический сид ``stand.run``;
2) ``tools.replay.lecture_scenes.py`` существует и даёт каталог сцен владельца: «вопрос под руку», «перебивание»,
   «повтор последнего слова», «поправка числа», «быстрые вопросы», «смена темы», «молчание» — каждая сцена в трёх
   видах (как требует срез координатора);
3) калибровка: на настоящем звонке (запись из реплик) стенд ``run_sound`` возвращает долю совпавших реплик
   (matched / total) ≥ 0.80 — «совпало не меньше 80 % реплик (n из N)»;
4) отчёт по номерам функций реестра на двух сборках: функция ``registry_report`` (или ``report``) в модуле
   ``real_sound`` принимает два набора номеров функций реестра (два списка int) и возвращает таблицу/словарь
   с расхождением по номерам между сборками.

Красный: ни ``real_sound.py``, ни ``lecture_scenes.py`` ещё нет в ``tools/replay/`` — ``SoundStand``/``run_sound``,
каталог сцен владельца, калибровка ≥80 % и отчёт по номерам функций реестра отсутствуют. Все assert'ы падают на
AssertionError (не ImportError): импорты модулей обёрнуты, отсутствие модуля — это assert на поведение («модуль не создан»).
"""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                       # noqa: E402


# ---- настоящая запись звонка: реплики с их временем, текстом и ear-текстом (как в records/) ---------------------------
# вопрос под руку (в середине ответа), перебивание, повтор последнего слова, поправка числа, быстрые вопросы,
# смена темы, молчание — те же сцены, что каталог lecture_scenes должен давать из слов лекций владельца.
REAL_RECORD = [
    {'kind': 'question', 'text': 'Сколько будет 2+2', 'ear': 'сколько будет 2 2', 'onset': 1.0, 'offset': 2.0},
    {'kind': 'question', 'text': 'Под руку: а ставка налога какая', 'ear': 'под руку а ставка налога какая',
     'onset': 3.5, 'offset': 4.5},                                              # вопрос под руку
    {'kind': 'barge', 'text': 'перебиваю', 'ear': 'перебиваю', 'onset': 5.0, 'offset': 5.5},           # перебивание
    {'kind': 'repeat', 'text': 'повтори последнее слово', 'ear': 'повтори последнее слово',
     'onset': 7.0, 'offset': 8.0},                                              # повтор последнего слова
    {'kind': 'fix', 'text': 'Нет, не 2, а 3.', 'ear': 'нет не 2 а 3', 'onset': 9.0, 'offset': 10.0},  # поправка числа
    {'kind': 'question', 'text': 'Быстрый вопрос один', 'ear': 'быстрый вопрос один',
     'onset': 10.5, 'offset': 11.0},                                            # быстрые вопросы
    {'kind': 'question', 'text': 'Быстрый вопрос два', 'ear': 'быстрый вопрос два',
     'onset': 11.2, 'offset': 11.7},
    {'kind': 'question', 'text': 'Теперь про другое: что такое пульсары', 'ear': 'теперь про другое что такое пульсары',
     'onset': 13.0, 'offset': 14.0},                                            # смена темы
    {'kind': 'silence', 'text': '', 'ear': '', 'onset': 15.0, 'offset': 18.0},                         # молчание
]

# два набора номеров функций реестра (как две сборки: старая и новая) — номера из tests/registry
REGISTRY_OLD = [101, 102, 103, 201, 202, 301, 302, 401, 501, 705]
REGISTRY_NEW = [101, 102, 104, 201, 203, 301, 302, 402, 501, 708]


def _module_exists(name):
    spec = importlib.util.find_spec(name)
    return spec is not None


def test_real_sound_module_with_soundstand_and_run_sound_exists():
    """'готово, когда': «Влить стенд настоящего звука (tools.replay.real_sound.py)». Модуль ``tools.replay.real_sound``
    должен существовать и давать класс ``SoundStand`` с методом ``run_sound``, который принимает запись (список реплик
    с временем/текстом/ear) и гонит её через НАСТОЯЩИЙ ControlledMedia (не синтетический сид ``stand.run``).
    Красный: файла ``tools.replay.real_sound.py`` нет — ``find_spec`` возвращает None, assert на наличие модуля падает."""
    assert _module_exists('tools.replay.real_sound'), (
        'tools.replay.real_sound не существует: стенд настоящего звука не влит'
    )
    from tools.replay import real_sound as RS
    assert hasattr(RS, 'SoundStand'), (
        'tools.replay.real_sound не даёт SoundStand: стенд настоящего звука не определён'
    )
    assert hasattr(RS.SoundStand, 'run_sound') or hasattr(RS, 'run_sound'), (
        'SoundStand не имеет метода run_sound: стенд нельзя запустить на записи'
    )


def test_lecture_scenes_module_with_owner_scene_catalog_exists():
    """'готово, когда': «lecture_scenes.py», «каталог сценариев по сценам владельца». Модуль ``tools.replay.lecture_scenes``
    должен существовать и давать каталог сцен владельца — не менее семи сцен: «вопрос под руку», «перебивание»,
    «повтор последнего слова», «поправка числа», «быстрые вопросы», «смена темы», «молчание». Каталог должен быть
    доступен как ``lecture_scenes.CATALOG`` (список/словарь сцен) или ``lecture_scenes.scenes()``.
    Красный: файла ``tools.replay.lecture_scenes.py`` нет — assert на наличие модуля падает."""
    assert _module_exists('tools.replay.lecture_scenes'), (
        'tools.replay.lecture_scenes не существует: каталог сцен владельца из слов лекций не влит'
    )
    from tools.replay import lecture_scenes as LS
    # каталог: либо словарь CATALOG, либо функция scenes(), возвращающая список имён сцен
    if hasattr(LS, 'CATALOG'):
        catalog = LS.CATALOG
        names = list(catalog.keys()) if isinstance(catalog, dict) else [s.get('name', '') for s in catalog]
    elif hasattr(LS, 'scenes') and callable(LS.scenes):
        names = [s.get('name', '') if isinstance(s, dict) else str(s) for s in LS.scenes()]
    else:
        names = []
    required = ['вопрос под руку', 'перебивание', 'повтор последнего слова', 'поправка числа',
                'быстрые вопросы', 'смена темы', 'молчание']
    missing = [r for r in required if not any(r in str(n) for n in names)]
    assert not missing, (
        f'каталог сцен владельца не содержит обязательных сцен: {missing}; найдено: {names}'
    )
    # каждая сцена должна быть в трёх видах (как требует срез координатора: «каждая сцена в трёх видах»)
    if hasattr(LS, 'CATALOG') and isinstance(LS.CATALOG, dict):
        for scene_name, variants in LS.CATALOG.items():
            if scene_name in required:
                assert len(variants) >= 3, (
                    f'сцена «{scene_name}» имеет {len(variants)} видов, а должно быть ≥3 (срез координатора)'
                )


def test_run_sound_drives_the_real_controlled_media_and_returns_matched_over_total():
    """'готово, когда': «тест через ControlledMedia», «калибровка ≥80 %». ``SoundStand.run_sound`` на настоящей записи
    (список реплик с временем/текстом/ear) должен вернуть результат с долей совпавших реплик (matched / total) ≥ 0.80.
    Стенд гонит НАСТОЯЩИЙ ControlledMedia (тот же ``tools.replay.stand.Stand``, что и ``stand.run``), а не макет.
    Красный: ``run_sound`` не существует или не возвращает калибровку — assert на поведение падает."""
    assert _module_exists('tools.replay.real_sound'), (
        'tools.replay.real_sound не существует: run_sound не на чем вызвать'
    )
    from tools.replay import real_sound as RS
    stand = RS.SoundStand(seed=0, length=30.0)
    try:
        result = stand.run_sound(REAL_RECORD)
        # результат должен нести калибровку: долю совпавших реплик (n из N)
        matched = getattr(result, 'matched', None)
        total = getattr(result, 'total', None)
        if matched is None or total is None:
            # возможно, результат — словарь
            if isinstance(result, dict):
                matched = result.get('matched', result.get('n', result.get('совпало')))
                total = result.get('total', result.get('N', result.get('всего')))
        assert matched is not None and total is not None, (
            f'run_sound не вернул калибровку (matched/total): результат {result!r}'
        )
        ratio = matched / total if total else 0.0
        assert ratio >= 0.80, (
            f'калибровка {ratio:.2f} ({matched} из {total}) ниже 80 %: стенд настоящего звука не достигает требуемой точности'
        )
    finally:
        if hasattr(stand, 'close'):
            stand.close()


def test_registry_report_on_two_builds_numbers_functions():
    """'готово, когда': «отчёт по номерам функций реестра на двух сборках». Модуль ``real_sound`` (или ``lecture_scenes``)
    должен давать функцию ``registry_report`` (или ``report``), которая принимает два набора номеров функций реестра
    (два списка int — старая и новая сборка) и возвращает таблицу/словарь с расхождением по номерам: какие номера
    появились, какие исчезли, какие остались. Красный: такой функции нет — assert на наличие падает."""
    assert _module_exists('tools.replay.real_sound'), (
        'tools.replay.real_sound не существует: отчёт по номерам функций реестра не на чем построить'
    )
    from tools.replay import real_sound as RS
    report_fn = getattr(RS, 'registry_report', None) or getattr(RS, 'report', None)
    assert report_fn is not None and callable(report_fn), (
        'tools.replay.real_sound не даёт функции registry_report/report: отчёт по номерам функций реестра на двух сборках не построить'
    )
    report = report_fn(REGISTRY_OLD, REGISTRY_NEW)
    # отчёт должен называть номера, которые появились в новой сборке и исчезли из старой
    if isinstance(report, dict):
        keys = list(report.keys())
    else:
        keys = [str(k) for k in report] if hasattr(report, '__iter__') else []
    assert keys, f'registry_report вернул пустой отчёт: {report!r}'
    # в отчёте должны быть следы обеих сборок (старая и новая) — расхождение по номерам
    has_new = any('new' in str(k).lower() or 'новая' in str(k).lower() or 'added' in str(k).lower() or 'появилось' in str(k).lower() for k in keys)
    has_old = any('old' in str(k).lower() or 'старая' in str(k).lower() or 'removed' in str(k).lower() or 'исчезло' in str(k).lower() for k in keys)
    assert has_new and has_old, (
        f'отчёт registry_report не несёт обеих сборок (старая/новая): ключи {keys}'
    )


def test_the_stand_replay_recording_entry_point_drives_real_controlled_media_with_real_sound():
    """'готово, когда': «тест через ControlledMedia». Точка входа ``replay_recording`` стенда (из U103) должна принимать
    запись (список реплик с временем/текстом/ear) и гнать её через настоящий ControlledMedia с проверкой A2 — это тот же
    путь, что ``SoundStand.run_sound`` использует для настоящего звука. Красный: ``replay_recording`` не существует в
    модуле стенда — assert на наличие функции падает."""
    out = S.run(0, length=10.0)
    try:
        assert hasattr(S, 'replay_recording'), (
            'tools.replay.stand не имеет replay_recording: запись нельзя прогнать через стенд настоящим звуком'
        )
        result = S.replay_recording(REAL_RECORD)
        assert hasattr(result, 'violations') or hasattr(result, 'matched'), (
            f'replay_recording вернула {type(result).__name__} без violations/matched: поведение стенда не проверено'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
