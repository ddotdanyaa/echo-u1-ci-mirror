"""ROW-E73.1.2: replay «пятнадцатый счёт» через настоящий ControlledMedia даёт непустой ответ без «Не нашёл».

До правки карточки тест КРАСНЫЙ (отказ no_source_current_data, ложное «Не нашёл» за 0,2 с);
после правки Task 2 — ЗЕЛЁНЫЙ.
"""
import pytest

pytest.importorskip("echo_sync.controlled_media")


def test_replay_fifteenth_count_has_answer():
    from echo_sync.controlled_media import ControlledMedia

    media = ControlledMedia()
    out = media.replay('пятнадцатый счёт')
    assert out and 'Не нашёл' not in out
