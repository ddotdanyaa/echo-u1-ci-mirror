"""Карточка ROW-E20.2: multi-party dialogue handling with corrections and background noise in ControlledMedia.

Проверка: pytest tests/verify/kind_a/test_v_E20.py::test_controlled_media_long_dialogue_handling
(имя будущей проверки; файла в дереве нет — вся проверка написана здесь, через настоящий код проекта).

До правки кода тест красный: ControlledMedia ещё не разделяет длинные многопоточные диалоговые
потоки с фоновым шумом и не применяет mid-utterance corrections. После правки кода (фон и
corrections в ControlledMedia, path R / fac-135 в echo_sync) он зелёный.
"""
import pytest


def test_controlled_media_long_dialogue_handling(tmp_path, no_lead):
    """Длинный многопоточный диалог: два говорящих с перекрытиями (interrupter), фоновый шум и
    mid-utterance correction. Настоящий код проекта (echo_sync.controlled_media.ControlledMedia)
    должен разделить потоки по говорящим, сохранить независимые формулировки при смене говорящего
    и вернуть исправленную (corrected) транскрипцию, а не сырой поток с шумом.
    """
    from echo_sync.controlled_media import ControlledMedia

    settings = {
        "dialogue": {
            "speakers": 2,
            "interrupter_overlaps": True,
            "background_noise": True,
            "corrections": True,
        },
        "long_conversation": True,
    }
    controller = object()

    media = ControlledMedia.for_call(settings, controller, clock=lambda: 0.0)

    dialogue_stream = [
        {"speaker": 0, "text": "начинаю отчёт по девятнадцатому", "t": 0.0},
        {"speaker": 1, "text": "шум улицы", "t": 0.4, "noise": True},
        {"speaker": 0, "text": "девятнадцатый — это", "t": 0.8},
        {"speaker": 0, "text": "двадцатый", "t": 1.0, "correction": True},
        {"speaker": 1, "text": "перебиваю: уточни номер", "t": 1.1, "overlap": True},
    ]

    result = media.handle_dialogue(dialogue_stream)

    assert result is not None
    separated = result.get("separated") or result.get("streams")
    assert separated is not None, "multi-party dialogue streams must be separated by speaker"
    assert len(separated) >= 2, "both speakers must remain separate across the long dialogue"

    texts = [s.get("text") or s.get("transcript") or "" for s in separated]
    joined = " ".join(texts)
    assert "двадцатый" in joined, "mid-utterance correction must be preserved in the transcription"
    assert "уточни номер" in joined, "interrupter overlap must be preserved across speaker transition"
    assert "шум улицы" not in joined or result.get("noise_removed") is True, (
        "background noise must be separated from the dialogue audio"
    )

    assert result.get("corrections_applied") is True or any(
        s.get("corrected") for s in separated
    ), "runtime speech corrections must be applied to the dialogue"
