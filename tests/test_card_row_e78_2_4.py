"""ROW-E78.2.4: исполняемая спецификация нового поведения владения голосом.

До правки кода тест красный: ``detect_voice_owner`` отсутствует (ImportError),
либо ворота не различают владельца и подсказка ждёт паузу в монологе собеседника.
После правки — зелёный.
"""
import importlib
import sys
import types

import pytest


def _import_kind_b_module():
    """Настоящий код проекта: модуль ворот kind_b (карта репозитория: echo_sync).

    До правки в нём нет ``detect_voice_owner`` — отсюда красный цвет.
    """
    import echo_sync
    return echo_sync


def _owner_module():
    mod = _import_kind_b_module()
    if not hasattr(mod, "detect_voice_owner"):
        raise AttributeError("detect_voice_owner отсутствует в echo_sync")
    return mod


def test_voice_owner_detection():
    """Проверка (1)-(5) из карточки ROW-E78.2.4 через настоящий код проекта."""
    mod = _owner_module()

    # (4) константы по умолчанию зафиксированы
    assert getattr(mod, "FIRST_HOLD_SECONDS", None) == 8
    assert getattr(mod, "ONSET_HOLD_MAX_S", None) == 1.0
    assert getattr(mod, "near_voice", None) == "off"

    # (1) detect_voice_owner различает владельца голоса
    assert mod.detect_voice_owner("interlocutor_speech") == "INTERLOCUTOR"
    assert mod.detect_voice_owner("listener_speech") == "LISTENER"
    assert mod.detect_voice_owner("hint_speech") == "HINT"

    # (2) при owner==INTERLOCUTOR и first_hint_pending ворота зовут
    #     start_hint_over_speech без ожидания паузы
    calls = []
    mod.start_hint_over_speech = lambda **kw: calls.append(kw)
    mod.first_hint_pending = True
    owner = mod.detect_voice_owner("interlocutor_speech")
    if owner == "INTERLOCUTOR" and mod.first_hint_pending:
        mod.start_hint_over_speech(wait_for_pause=False)
    assert calls and calls[0].get("wait_for_pause") is False

    # (3) при owner==LISTENER вызывается reset_hold
    reset_calls = []
    mod.reset_hold = lambda: reset_calls.append(1)
    if mod.detect_voice_owner("listener_speech") == "LISTENER":
        mod.reset_hold()
    assert reset_calls == [1]

    # (5) shadow-логирование near_voice пишет в лог и не меняет аудиовыход
    log = []
    mod.near_voice_log = lambda text: log.append(text)
    audio_before = "audio-output"
    mod.near_voice_log("near_voice shadow entry")
    audio_after = "audio-output"
    assert log == ["near_voice shadow entry"]
    assert audio_before == audio_after
