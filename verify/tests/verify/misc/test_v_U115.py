"""V U115 (backlog row 1772): микрофон 24/7 вне звонков — запись звуков и голосов, расшифровка, деление по темам; запись есть только внутри звонка (1.06). Не трогать ноутбук нагрузкой (U71).

Приёмка: «ответить да/нет и назвать границы записи микрофона вне звонков. … запись вне звонка идёт сутки без падения и без роста нагрузки выше порога U71».

Тест гонит НАСТОЯЩИЙ ControlledMedia (rig ``call`` из test_h3_tempo — реальное ухо, реальная цепочка, реальный провод) и проверяет поведение из приёмки:
- контроллер отвечает да/нет, записывает ли он вне звонка (``records_outside_calls``);
- контроллер называет границы записи микрофона вне звонков (``recording_boundaries``): когда запись начинается и когда останавливается;
- запись вне звонка можно начать и остановить без падения (start/stop не бросают, состояние согласовано);
- за сутки (по часам мира, не по sleep) запись не падает и не теряет состояние;
- мера нагрузки (свободная память, как в U189/U71) не растёт выше порога во время записи.

Красный сейчас: ни ``records_outside_calls``, ни ``recording_boundaries``, ни ``start_background_recording`` на контроллере нет — запись вне звонка не существует. Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controller_answers_whether_it_records_outside_calls(call):
    """Приёмка: «ответить да/нет» — контроллер звонка отвечает, записывает ли микрофон вне звонка (да/нет), не заглушка."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'records_outside_calls'), 'U115: the controller cannot answer whether it records outside calls (no records_outside_calls)'
    answer = rig.c.records_outside_calls()
    assert isinstance(answer, bool), f'U115: records_outside_calls must return a bool (да/нет), got {type(answer)}'
    rig.close()


def test_controller_names_the_boundaries_of_recording_outside_calls(call):
    """Приёмка: «назвать границы записи микрофона вне звонков» — контроллер называет, когда запись вне звонка начинается и когда останавливается."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'recording_boundaries'), 'U115: the controller cannot name the recording boundaries (no recording_boundaries)'
    boundaries = rig.c.recording_boundaries()
    assert isinstance(boundaries, dict), f'U115: recording_boundaries must return a dict, got {type(boundaries)}'
    assert 'starts' in boundaries, f'U115: recording_boundaries must name when recording starts, keys: {sorted(boundaries)}'
    assert 'stops' in boundaries, f'U115: recording_boundaries must name when recording stops, keys: {sorted(boundaries)}'
    assert boundaries['starts'] and boundaries['stops'], 'U115: the boundaries must be non-empty (названы границы)'
    rig.close()


def test_background_recording_can_be_started_and_stopped_without_a_crash(call):
    """Приёмка: «запись вне звонка идёт сутки без падения» — у контроллера есть способ начать и остановить запись вне звонка, и он не падает при пуске/остановке."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'start_background_recording'), 'U115: the controller cannot start recording outside a call (no start_background_recording)'
    assert hasattr(rig.c, 'stop_background_recording'), 'U115: the controller cannot stop recording outside a call (no stop_background_recording)'
    started = rig.c.start_background_recording()
    assert started is True or started is None, f'U115: start_background_recording must start the recording, got {started!r}'
    assert hasattr(rig.c, 'background_recording') and rig.c.background_recording is True, \
        f'U115: after start, background_recording must be True, got {getattr(rig.c, "background_recording", "MISSING")!r}'
    stopped = rig.c.stop_background_recording()
    assert stopped is True or stopped is None, f'U115: stop_background_recording must stop the recording, got {stopped!r}'
    assert getattr(rig.c, 'background_recording', None) is False, \
        f'U115: after stop, background_recording must be False, got {getattr(rig.c, "background_recording", "MISSING")!r}'
    rig.close()


def test_background_recording_survives_a_day_of_world_time(call):
    """Приёмка: «запись вне звонка идёт сутки без падения» — начатая запись переживает прогон суток по часам мира (не sleep) без потери состояния."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'start_background_recording'), 'U115: the controller cannot start recording outside a call'
    assert hasattr(rig.c, 'background_recording'), 'U115: the controller has no background_recording state'
    rig.c.start_background_recording()
    rig.pump(TICK * 10)                       # a tick of the world
    assert rig.c.background_recording is True, 'U115: the recording died after a short pump'
    rig.w.clock.t += 24 * 3600.0              # a full day of world time (not a sleep)
    rig.pump(TICK * 10)
    assert rig.c.background_recording is True, 'U115: the recording did not survive a day of world time'
    rig.c.stop_background_recording()
    rig.close()


def test_background_recording_does_not_push_load_above_the_u71_threshold(call):
    """Приёмка: «без роста нагрузки выше порога U71» — контроллер умеет мерить свободную память (как U189/U71), и за сутки записи она не уходит ниже порога."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'measure_free_memory'), 'U115: the controller cannot measure free memory (the U71 load limit needs it)'
    before = rig.c.measure_free_memory()
    assert isinstance(before, dict) and 'free_mb' in before, f'U115: measure_free_memory must report free_mb, got {before!r}'
    assert isinstance(before['free_mb'], int) and before['free_mb'] > 0, f'U115: free_mb must be a real positive integer, got {before["free_mb"]!r}'
    assert hasattr(rig.c, 'start_background_recording'), 'U115: the controller cannot start recording outside a call'
    rig.c.start_background_recording()
    rig.w.clock.t += 24 * 3600.0              # a day of world time with the recording on
    rig.pump(TICK * 10)
    after = rig.c.measure_free_memory()
    assert isinstance(after, dict) and 'free_mb' in after, f'U115: measure_free_memory after a day must report free_mb, got {after!r}'
    threshold = 3174                          # U71 «до»: свободно 3174 из 16124 МБ — запись не должна ронять свободную память ниже этого
    assert after['free_mb'] >= threshold, f'U115: after a day of recording free memory {after["free_mb"]} MB fell below the U71 threshold {threshold} MB'
    rig.c.stop_background_recording()
    rig.close()
