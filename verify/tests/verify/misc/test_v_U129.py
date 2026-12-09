"""U129: вычистить две расшифровки звонков из истории приватного репозитория — после конца облачных сессий
поиск по истории даёт 0 вхождений.

Реальный ControlledMedia через фикстуру ``call``: в журнал (ledger) записываются две расшифровки
пользовательских реплик, звонок закрывается (end_call — конец облачных сессий), и в истории не должно
остаться ни одной из них.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests'))

from test_h3_tempo import call  # noqa: E402

TRANSCRIPT_1 = 'Первая расшифровка звонка 13 нояб 14:17'
TRANSCRIPT_2 = 'Вторая расшифровка звонка 13 нояб 15:32'


def _texts(ledger):
    return [t.get('text', '') for t in ledger.history()]


def test_U129_transcripts_removed_from_history_after_call_ends(call):
    """Приёмка: «вычистить две расшифровки из истории приватного репозитория, проверить 0 вхождений».
    После закрытия звонка (end_call — конец облачных сессий) в истории не должно быть ни одной из двух
    записанных расшифровок."""
    rig = call(fast_text='on')
    c = rig.c

    # Записать две расшифровки в историю (ledger)
    c.ledger.apply({'type': 'turn.done', 'turn': {'id': 't1', 'role': 'user', 'transcript': TRANSCRIPT_1}})
    c.ledger.apply({'type': 'turn.done', 'turn': {'id': 't2', 'role': 'user', 'transcript': TRANSCRIPT_2}})

    # Предусловие: обе расшифровки видны в истории
    texts = _texts(c.ledger)
    assert TRANSCRIPT_1 in texts, 'precondition: the first transcript must be in the history'
    assert TRANSCRIPT_2 in texts, 'precondition: the second transcript must be in the history'

    # Конец облачных сессий — закрыть звонок
    c.end_call()

    # После — поиск по истории даёт 0 вхождений
    texts = _texts(c.ledger)
    assert TRANSCRIPT_1 not in texts, 'U129: the first transcript must be gone from the history after the call ends (0 occurrences)'
    assert TRANSCRIPT_2 not in texts, 'U129: the second transcript must be gone from the history after the call ends (0 occurrences)'

    rig.close()
