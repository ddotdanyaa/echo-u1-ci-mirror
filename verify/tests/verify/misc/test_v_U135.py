"""V U135 (backlog row 1792): transfer into code the donor mechanics from 14.11 (LiveKit Agents, AI Meeting Assistant, end of phrase, local RAG, audio capture).

Acceptance («Готово, когда»): «нет таблицы по 5 донорам (LiveKit, Meeting Assistant, конец фразы, локальный RAG, захват аудио) с коммитом файл:строка или отказом — новая (14.11, из разбора всех сообщений владельца) [уровень 1]».
State: «По каждому донору: коммит в claude/one со ссылкой файл:строка или отказ с причиной; без кода не закрывается».

The «конец фразы» donor (end of phrase by intonation fall, not a stop word) must be transferred into the DEFAULT behaviour: a real
``ControlledMedia`` built with the profile's own settings (no explicit ``end_intonation``) must mark the LAST portion of a closed
answer with ``end='fall'`` in the cue it hands the synthesizer — the fall speaks the last word lower. Red now: the default is
'off' and the last portion's cue carries no ``end`` — the donor has not been transferred into the default behaviour.
"""
import tempfile
from pathlib import Path
from unittest.mock import patch

from echo_sync.controlled_media import ControlledMedia
from echo_sync.settings import CALL_SETTINGS


def _controller():
    """A real ControlledMedia built exactly as the host builds it: the profile's own settings, no explicit end_intonation."""
    return ControlledMedia(Path(tempfile.mkdtemp()) / 'state.sqlite3', session_id='native-probe-' + '0' * 32,
                           settings=CALL_SETTINGS, source_delivery='delegation', session_context_fallback=True,
                           lookup_policy='required', first_useful_gate=True, coalesce_seconds=3.2, quiet_reopen=True)


def _last_portion_state():
    """A closed answer whose current chunk is the last one — the «конец фразы» is about this very cue."""
    return {'revision': 1, 'chunks': ['Спад производства привёл', 'к росту цен.'], 'chunk_index': 1, 'completed': True,
            'streaming': False, 'stream_waiting_next': False, 'pending_turn': None, 'replay_last': 1}


def test_the_end_of_phrase_donor_marks_the_last_portion_cue_by_default():
    """Acceptance: the «конец фразы» donor is the DEFAULT behaviour — the cue of the LAST portion of a closed answer carries
    ``end='fall'`` without the profile having to set ``end_intonation``. On the base the default is 'off': the cue carries no
    ``end`` and the donor has not been transferred into the default behaviour."""
    c = _controller()
    with patch.object(ControlledMedia, 'state', return_value=_last_portion_state()):
        cue = c._cue('к росту цен.')[0]
    assert cue.get('end') == 'fall', (
        f'the end-of-phrase donor is not the default: the last portion cue end is {cue.get("end")!r}, expected "fall"'
    )
