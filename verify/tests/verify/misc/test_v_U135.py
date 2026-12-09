"""V U135 (backlog row 1792): перенос в код механик доноров от 14.11 — «конец фразы» (LiveKit Agents, AI Meeting Assistant, конец фразы, локальный RAG, захват аудио).

Приёмка («Готово, когда»): «нет таблицы по 5 донорам ...». Состояние: «По каждому донору: коммит ... или отказ с причиной; без кода не закрывается».

Донор «конец фразы» (конец фразы падением интонации, а не стоп-словом) обязан быть перенесён в ПОВЕДЕНИЕ ПО УМОЛЧАНИЮ:
настоящий ``ControlledMedia``, собранный настройками профиля без явного ``end_intonation`` (профиль не задаёт ключ вовсе),
обязан пометить ПОСЛЕДНЮЮ порцию закрытого ответа ``end='fall'`` в куе, который он отдаёт синтезатору, — падение договаривает
последнее слово тише. Средняя порция при этом идёт без ``end`` (падение — только у последней). Красный сейчас: умолчание —
'off', и куе последней порции не несёт ``end`` вовсе — донор не перенесён в поведение по умолчанию.
"""
import tempfile
from pathlib import Path
from unittest.mock import patch

from echo_sync.controlled_media import ControlledMedia
from echo_sync.settings import CALL_SETTINGS, controller_settings


def _default_controller():
    """A real ControlledMedia built exactly as the host builds a call's controller: the ONE builder
    ``controller_settings`` over a profile that does not set ``end_intonation`` (the key is absent, not 'off')."""
    settings = controller_settings({})
    return ControlledMedia(Path(tempfile.mkdtemp()) / 'state.sqlite3', session_id='native-probe-' + '0' * 32,
                           settings=settings, source_delivery='delegation', session_context_fallback=True,
                           lookup_policy='required', first_useful_gate=True, coalesce_seconds=3.2, quiet_reopen=True)


def _cue(controller, state, text):
    """The synthesizer-facing cue the controller hands for ``text`` when the session state is ``state`` — the real ``_cue``."""
    with patch.object(ControlledMedia, 'state', return_value=state):
        return controller._cue(text)[0]


def test_the_end_of_phrase_donor_is_the_default_for_the_last_portion_only():
    """Acceptance: the «конец фразы» donor is the DEFAULT behaviour — with a profile that never sets ``end_intonation``,
    the LAST portion of a closed answer carries ``end='fall'`` in the cue handed the synthesizer, and a middle portion
    carries no ``end``. On the base the default is 'off': the last portion's cue carries no ``end`` either."""
    c = _default_controller()
    closed_last = {'revision': 1, 'chunks': ['Спад производства привёл', 'к росту цен.'], 'chunk_index': 1, 'completed': True,
                   'streaming': False, 'stream_waiting_next': False, 'pending_turn': None, 'replay_last': 1}
    middle = {'revision': 1, 'chunks': ['Спад производства привёл', 'к росту цен.'], 'chunk_index': 0, 'completed': False,
              'streaming': True, 'stream_waiting_next': False, 'pending_turn': None, 'replay_last': 1}

    last_cue = _cue(c, closed_last, 'к росту цен.')
    assert last_cue.get('type') == 'speak', f'the cue handed the synthesizer must be a speak cue, got {last_cue.get("type")!r}'
    assert last_cue.get('end') == 'fall', (
        f'the end-of-phrase donor is not the default: the last portion cue end is {last_cue.get("end")!r}, expected "fall" '
        f'(cue keys: {sorted(last_cue)})')

    middle_cue = _cue(c, middle, 'Спад производства привёл')
    assert middle_cue.get('end') != 'fall', (
        f'the fall must belong to the LAST portion only: the middle portion cue end is {middle_cue.get("end")!r}')
