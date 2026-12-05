"""Карточка ROW-E05.2: для каждого ask связать все звенья задержки в одной строке вывода.

Звенья: evidence -> распознавание -> допуск -> пригодный текст -> approval -> TTS ->
очередь/PCM -> устройство. Шкалы времени не смешиваются: у каждой колонки своя единица
(секунды первого токена, миллисекунды PCM-очереди, тики журнала), указанная явно.
"""
import pytest

LINKS = (
    'evidence_ms',
    'recognition_ms',
    'admission_ms',
    'usable_text_ms',
    'approval_ms',
    'tts_ms',
    'queue_pcm_ms',
    'device_ms',
)

UNITS = ('s', 'ms', 'ticks')


@pytest.fixture
def three_asks(no_lead):
    """Три ask, как 616 заданий I2b: два со звуком, один без (424/616 со звуком)."""
    return [
        {'ask_id': 'ask-1', 'has_audio': True},
        {'ask_id': 'ask-2', 'has_audio': False},
        {'ask_id': 'ask-3', 'has_audio': True},
    ]


def test_each_ask_has_all_links(three_asks):
    """Каждая выходная строка содержит все 8 звеньев с непустыми значениями и явной единицей шкалы."""
    from echo_sync.instant import Instant

    bank = [{'id': a['ask_id'], 'q': 'сколько', 'alt': ['19']} for a in three_asks]
    rows = Instant(bank).for_call()

    assert len(rows) == 3
    for row in rows:
        assert set(LINKS) <= set(row.keys()), row.keys()
        for link in LINKS:
            assert row[link] is not None and row[link] != '', link
            unit = row.get(link + '_unit')
            assert unit in UNITS, (link, unit)
        # шкалы не смешаны: у каждой колонки ровно одна единица, и она указана явно
        for link in LINKS:
            assert row[link + '_unit'] in UNITS
