"""ROW-E78.3.4: исполняемая спецификация сцены E78.

Три сценария:
  1. tempo off — слушатель в монологе собеседника получает предел 2.5 с, не 30 с.
  2. tempo on — первая подсказка стартует по owner == INTERLOCUTOR из
     detect_voice_owner, без ожидания паузы.
  3. shadow(near_voice) — near_voice_decision пишется в лог, current_output
     возвращается без изменений.

Тест красный до правки кода (старое поведение: 30 с, нет лога тени),
зелёный после реализации подзадач 1-3. Проверка идёт через настоящий код
проекта; новые имена (scene_E78_limit, detect_voice_owner, near_voice_decision)
называет карточка — их создаст следующий шаг правки кода.
"""
import logging

import pytest

from echo_sync import controlled_media


def test_scene_E78_limits_and_shadow(tmp_path, monkeypatch):
    tempo_off, tempo_on = "tempo_off", "tempo_on"

    # --- Сценарий 1: tempo off — предел 2.5 с, не 30 с. ---
    limit = controlled_media.scene_E78_limit(tempo_off, owner=None, monologue=True)
    assert limit == 2.5, f"tempo off предел слушателя в монологе — 2.5 с, получено {limit}"

    # --- Сценарий 2: tempo on — старт по owner == INTERLOCUTOR, без ожидания паузы. ---
    owner = controlled_media.detect_voice_owner(tempo_on)
    assert owner == controlled_media.INTERLOCUTOR, (
        f"tempo on первая подсказка стартует по владельцу INTERLOCUTOR, получено {owner}"
    )
    waited = controlled_media.scene_E78_pause_wait(tempo_on, owner)
    assert waited == 0, f"tempo on не ждёт паузы перед стартом по владельцу, получено ожидание {waited}"

    # --- Сценарий 3: shadow(near_voice) — лог пишется, выход не меняется. ---
    current_output = "диагностика готова"
    log_path = tmp_path / "near_voice.log"
    handler = logging.FileHandler(str(log_path), encoding="utf-8")
    logger = logging.getLogger("echo_sync.controlled_media.near_voice")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        returned = controlled_media.near_voice_decision(current_output, logger=logger)
        assert returned == current_output, (
            f"тень near_voice возвращает current_output без изменений, получено {returned!r}"
        )
    finally:
        logger.removeHandler(handler)
    logged = log_path.read_text(encoding="utf-8")
    assert "near_voice_decision" in logged, (
        f"тень near_voice пишет решение в лог, лог пуст: {logged!r}"
    )
