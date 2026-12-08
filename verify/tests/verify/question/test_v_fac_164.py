"""fac-164 (ROW-fac-164, backlog 3076, P2): Красные базы test_fn_2_01 тест 8c (3 теста с русскими параметрами) — прочитать причину падения в junit.
Приёмка строки: «Подскажи мне …» без вопросительного слова при ответе облака без текстовой модели — judge question_imperative, решение question (не silent), подсказка есть.

Тест гоняет НАСТОЯЩИЙ ControlledMedia (helpers_night_memory.Call, как test_fn_2_01: стенд fast_text=off, облако отвечает само), проверяет ПОВЕДЕНИЕ из приёмки:
для трёх русских фраз-просьб без вопросительного слова облако подсказывает ответ (cue присутствует) И решение системы — question (admitted), а не silent (repeat_gate).
Сейчас решение silent/repeat_gate приходит после question и режет подсказку — тест красный.
"""
import logging
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import helpers_night_memory as M      # noqa: E402
import helpers_s6_state as S          # noqa: E402

LIVE = {
    'preset': 'meaning', 'portion_sense': 'off', 'abbreviations': {}, 'ack_match': 'stem', 'on_mismatch': 'replay_if_attempt', 'local_ear': 'act',
    'ear_early_ms': 0, 'ear_vocab': 'off', 'fast_text': 'off', 'text_transport': 'http', 'reserve_text': 'on', 'prompt_tempo': 'ear',
    'ear_release': 'on', 'prepare_wide': 'off', 'ear_job': 'on', 'turn_mark': 'off', 'cloud_form': 'on', 'ear_lookup': 'on', 'tail_guard': 'on',
    'material_pick': 'on', 'warm_start': 'on', 'quick_math': 'on', 'instant': 'on', 'repeat_rule': 'on', 'dictation': 'off',
    'dictation_cycle': 'on', 'stumble_place': 'on', 'resume_word': 'on', 'instant_rank': 'on', 'instant_rank2': 'on', 'two_witnesses': 'on',
    'fast_private': 'off', 'stop_in_flight': 'on', 'gate_text': 'off',
    'bank_rejoin': 'on', 'brain_short': 'off', 'ear_command_early': 'off', 'pcm_cache_mb': 800, 'pcm_record': 'on',
    'pcm_record_calls': 200, 'pcm_record_mb': 8192, 'pcm_record_call_mb': 1200, 'facts_journal': 'on',
    'v5_answer_gate': 'shadow', 'adopt_missing_words': 1, 'spare_helper': 'on', 'near_voice': 'off', 'voice_gain': 4.0, 'voice_presence': 3.0,
    'open_overlap': 'on', 'echo_guard': False, 'inline_repeat': False, 'max_auto_repeats': 3, 'record_mode': 'earned', 'local_onset': 'on',
    'local_fallback': 'on', 'conversation_ledger': 'memory', 'recall_words': 'on', 'input_state': 'on', 'lang_turn': 'shadow',
}
NOT_ON_THE_SERVER = {'topic_recap': 'off'}


def _hear(tmp_path, said, cloud_text, caplog):
    """Speak ``said``, the cloud answers with ``cloud_text`` (fast_text=off, no text model)."""
    caplog.set_level(logging.INFO, logger='echo-sync')
    call = M.Call(tmp_path, mind=lambda r: '', **{**LIVE, **NOT_ON_THE_SERVER})
    try:
        call.say(said)
        call.pump(0.5)
        call.w.feed(S.turn_created('a1', 'assistant', 'О'))
        call.w.feed(S.turn_done('a1', 'assistant', ' ' + cloud_text))
        call.pump(8.0, 1.0)
        return call
    finally:
        call.close()


@pytest.mark.parametrize('said', ['Подскажи мне столицу Норвегии', 'Скажи мне название реки в Кракове', 'Подскажи мне номер нужного автобуса'])
def test_8c_request_without_question_word_cloud_cue_stays_and_decision_is_question(tmp_path, caplog, said):
    """Приёмка: «Подскажи мне …» без вопросительного слова при ответе облака — judge question_imperative, решение question (не silent), подсказка есть.
    Сейчас на текущем коде после question приходит silent/repeat_gate (подсказка режется) — assert на отсутствие silent падает."""
    cloud_text = 'Ответ облака.'
    call = _hear(tmp_path, said, cloud_text, caplog)
    decisions = [record.getMessage() for record in caplog.records if 'decision kind=' in record.getMessage()]
    assert cloud_text in call.cues(), f'подсказка облака не появилась в cues: {call.cues()}'
    assert any('kind=question' in d for d in decisions), f'нет решения question: {decisions}'
    assert not any('kind=silent' in d for d in decisions), f'решение silent не должно приходить: {decisions}'
