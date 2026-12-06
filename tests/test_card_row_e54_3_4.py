"""Карточка ROW-E54.3.4: итог 01 §1 'repeat over speech' count == 0 на live Р-05 replay.

Тест проверяет поведение через настоящий код проекта (хост, функции), а не заглушку
собственного изготовления. До правки кода он красный (нужного поведения ещё нет),
после правки — зелёный.

Проверка (карточка):
  test_v_E54.py::test_e54_guard_green asserts
    repeat_over_speech_count(replay='Р-05') == 0,
    hint_time within 2–3 s,
    and 0 repeats before onset.

Новые имена, которых ещё нет в коде проекта (их создаст следующий шаг правки кода):
  echo_sync.replay_counts.repeat_over_speech_count(replay: str) -> int
  echo_sync.replay_counts.hint_time_seconds(replay: str) -> float
  echo_sync.replay_counts.repeats_before_onset(replay: str) -> int
"""
import importlib

import pytest


REPLAY = "Р-05"


@pytest.fixture
def replay_counts():
    mod = importlib.import_module("echo_sync.replay_counts")
    importlib.reload(mod)
    return mod


def test_e54_guard_green(replay_counts):
    """Итог 01 §1 'repeat over speech' count == 0 на 15-с comma-cut Р-05 replay.

    hint fire time ≈ 2–3 s относительно stumble_detected_at; ни одного повтора
    до speech_onset; счётчик 'repeat over speech' по Р-05 равен 0.
    """
    assert replay_counts.repeat_over_speech_count(replay=REPLAY) == 0
    hint_time = replay_counts.hint_time_seconds(replay=REPLAY)
    assert 2.0 <= hint_time <= 3.0
    assert replay_counts.repeats_before_onset(replay=REPLAY) == 0
