"""V4 R31-6: «повтори последние N слов» — команда landmark_command повторяет последние N слов ждущей порции.

Настоящий ControlledMedia (rig ``call``). Не гоняется на ноутбуке: вердикт — облако. Красный тест — карточка дефекта для семейства P (порция).
"""
import pytest

from portion_kit import call, index, rig_of, utter      # noqa: F401 - call is the fixture


def test_repeat_last_two_words_of_the_waiting_portion(call):
    """«повтори последние два слова»: последние два слова ждущей порции («и сборов.») вновь сказаны системой."""
    rig = rig_of(call)
    rig.second_portion()
    rig.pump(0.5)
    utter(rig, 'повтори последние два слова', speech=1.5, turn='u3', final='повтори последние два слова')
    rig.pump(2.0)
    cues = [c.text for c in rig.cues() if c.text]
    assert 'и сборов.' in cues, f'Expected the last two words of the portion in cues, got {cues}'
