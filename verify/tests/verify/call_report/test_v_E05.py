"""ROW-E05: разложить задержку на одном потоке событий по всем звеньям цепочки (evidence -> распознавание -> допуск -> пригодный текст -> approval -> TTS -> очередь/PCM -> устройство).

Приёмка: для каждого ask связаны все звенья; шкалы времени не смешаны.

Невыполнено (research): звено «устройство» отсутствует — цепочка заканчивается на «первый PCM» (pcm, G_MIX/G_FRAME),
выдача звука в устройство (cue_end) не является узлом цепочки; на телефонном пути TTS/очередь/PCM слиты в G_MIX.
Тест гонит настоящий построитель отчёта (tools.call_report.build) и настоящую цепочку (latency_chain_kit.partition/phone_episodes)
на строках журнала звонка: у эпизода с cue_end цепочка обязана включать звено «устройство» (cue_end) и покрывать
интервал T0 -> cue_end, а не обрываться на первом PCM. Красный: сейчас steps всегда кончаются 'pcm' и cue_end не узел."""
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


def _cue(first, last=None, end_t=None):
    t = end_t if end_t is not None else first + 3000
    return {'t': t, 'ev': 'cue_end', 'status': 'completed', 'first_ms': first, 'last_ms': last if last is not None else first + 3000, 'frames': 150, 'text': 'x'}


ROWS = [
    {'t': 0, 'ev': 'call_open', 'wall': 'x', 'source': 'phone'}, {'t': 3000, 'ev': 'ready'},
    _ear(12100), {'t': 12500, 'ev': 'decision', 'kind': 'question', 'reason': 'ear_first'}, _cue(14000, end_t=18000),
    {'t': 70000, 'ev': 'call_close', 'elapsed_ms': 70000},
]


def _episodes(rows):
    chain = _chain()
    call = chain.parse_call(rows, 'x.jsonl')
    return [ep for ep in chain.phone_episodes(call) if ep.get('segments') is not None]


def test_the_chain_includes_the_device_link_cue_end_for_each_ask():
    rep = call_report.build(ROWS, 'x.jsonl', chain=_chain())
    steps = [key for ep in rep['episodes'] for key, _ in ep['steps']]
    assert steps, 'no episode steps in the report'
    assert 'cue_end' in steps, f'the device link (cue_end) is not a chain node; steps end at pcm: {rep["episodes"][0]["steps"]}'


def test_the_chain_covers_t0_to_device_output_not_only_to_first_pcm():
    eps = _episodes(ROWS)
    assert eps, 'no episode with segments was built'
    for ep in eps:
        total = sum(dur for _, dur in ep['segments'])
        first_pcm = ep['first_pcm_t']
        t0 = ep['t0']
        cue_end_mark = ep.get('cue_end_mark_ms')
        assert cue_end_mark is not None, 'cue_end mark is absent'
        device_span = (first_pcm - t0) + cue_end_mark
        # звено «устройство»: цепочка обязана доходить до cue_end (выдача звука в устройство), а не обрываться на первом PCM.
        assert total == device_span, f'chain sum {total} covers only T0->first PCM ({first_pcm - t0}), not T0->device output ({device_span})'
