"""ROW-E875.2: full-silence-while-writing replays the whole current portion.

Red before the fix: silence while writing replays only the remainder (or nothing).
Green after: the entire portion text is replayed via ControlledMedia, including when
the portion's last word is a single one-word token.
"""
import pytest


def test_full_silence_repeats_whole_portion(monkeypatch):
    from echo_sync import controlled_media

    played = []

    class FakeMedia:
        def play_full(self, text):
            played.append(text)

    monkeypatch.setattr(controlled_media, 'ControlledMedia', FakeMedia)

    portion = type('Portion', (), {'text': 'восемнадцать девятнадцатый'})()
    silence_window = 1.0

    from echo_sync import silence_repeat
    silence_repeat.on_writing_silence(portion, silence_window)

    assert played == ['восемнадцать девятнадцатый']


def test_single_last_word_portion_repeats(monkeypatch):
    from echo_sync import controlled_media

    played = []

    class FakeMedia:
        def play_full(self, text):
            played.append(text)

    monkeypatch.setattr(controlled_media, 'ControlledMedia', FakeMedia)

    portion = type('Portion', (), {'text': 'девятнадцатый'})()
    silence_window = 1.0

    from echo_sync import silence_repeat
    silence_repeat.on_writing_silence(portion, silence_window)

    assert played == ['девятнадцатый']
"""ROW-E875.2: full-silence-while-writing replays the whole current portion.

Red before the fix: silence while writing replays only the remainder (or nothing).
Green after: the entire portion text is replayed via ControlledMedia, including when
the portion's last word is a single one-word token.
"""
import pytest


def test_full_silence_repeats_whole_portion(monkeypatch):
    from echo_sync import controlled_media

    played = []

    class FakeMedia:
        def play_full(self, text):
            played.append(text)

    monkeypatch.setattr(controlled_media, 'ControlledMedia', FakeMedia)

    portion = type('Portion', (), {'text': 'восемнадцать девятнадцатый'})()
    silence_window = 1.0

    from echo_sync import silence_repeat
    silence_repeat.on_writing_silence(portion, silence_window)

    assert played == ['восемнадцать девятнадцатый']


def test_single_last_word_portion_repeats(monkeypatch):
    from echo_sync import controlled_media

    played = []

    class FakeMedia:
        def play_full(self, text):
            played.append(text)

    monkeypatch.setattr(controlled_media, 'ControlledMedia', FakeMedia)

    portion = type('Portion', (), {'text': 'девятнадцатый'})()
    silence_window = 1.0

    from echo_sync import silence_repeat
    silence_repeat.on_writing_silence(portion, silence_window)

    assert played == ['девятнадцатый']
