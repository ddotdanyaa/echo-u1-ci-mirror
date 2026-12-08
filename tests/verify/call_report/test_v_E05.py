"""ROW-E05: разложить задержку на одном потоке событий по всем звеньям цепочки (evidence -> распознавание -> допуск -> пригодный текст -> approval -> TTS -> очередь/PCM -> устройство).

Приёмка: для каждого ask связаны все звенья; шкалы времени не смешаны.
Невыполнено (research): звено «устройство» отсутствует — цепочка в отчёте заканчивается на 'pcm',
выдача звука в устройство (cue_end) не является узлом цепочки.
Тест гонит настоящий построитель отчёта (tools.call_report.build) и настоящую цепочку (latency_chain_kit)
на строках журнала звонка: у эпизода с cue_end отчёт обязан включать звено «устройство» (cue_end) в steps,
а сумма шагов обязана покрывать интервал T0 -> cue_end (выдача звука), а не обрываться на первом PCM.
Красный: сейчас steps копируются из ep['segments'] и всегда кончаются на 'pcm', cue_end не узел.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
import call_report  # noqa: E402


def _chain():
    spec = importlib.util.spec_from_file_location('latency_chain_kit', Path(__file__).with_name('latency_chain_kit.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules['latency_chain_kit'] = module
    spec.loader.exec_module(module)
    return module


def _ear(t, text='слова'):
    return {'t': t, 'ev': 'ear_final', 'text': text, 'kind': 'question', 'reason': 'question_word', 'lag_ms': 120, 'decode_ms': 50, 'speech_ms': 2000}


def _cue(first):
    return {'t': first + 3500, 'ev': 'cue_end', 'status': 'completed', 'first_ms': first, 'last_ms': first + 3000, 'frames': 150, 'text': 'x'}


ROWS = [
    {'t': 0, 'ev': 'call_open', 'wall': 'x', 'source': 'phone'}, {'t': 3000, 'ev': 'ready'},
    _ear(12100), {'t': 12500, 'ev': 'decision', 'kind': 'question', 'reason': 'ear_first'}, _cue(14000),
    {'t': 70000, 'ev': 'call_close', 'elapsed_ms': 70000},
]


def test_the_chain_includes_the_device_link_cue_end_and_covers_t0_to_device_output():
    chain = _chain()
    rep = call_report.build(ROWS, 'x.jsonl', chain=chain)
    assert rep['episodes'], 'no episodes in the report'
    ep = rep['episodes'][0]
    step_names = [name for name, _ in ep['steps']]
    # звено «устройство» (cue_end) обязано быть узлом цепочки, а не только отметкой
    assert 'cue_end' in step_names, f"the device link (cue_end) is not a chain node; steps: {step_names}"
    # сумма шагов обязана покрывать T0 -> выдача звука в устройство (pcm_ms + cue_end_mark_ms), а не только первый PCM
    kit_ep = next(e for e in chain.phone_episodes(chain.parse_call(ROWS, 'x.jsonl')) if e.get('segments') is not None)
    device_span = kit_ep['pcm_ms'] + (kit_ep.get('cue_end_mark_ms') or 0)
    total = sum(dur for _, dur in ep['steps'])
    assert total == device_span, f'chain sum {total} covers only T0->first PCM ({kit_ep["pcm_ms"]}), not T0->device output ({device_span}); steps: {ep["steps"]}'
