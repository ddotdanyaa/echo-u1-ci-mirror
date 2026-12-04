"""П7: драйвер повтора записанного звонка. Кладётся в tests/ дерева кандидата ТОЛЬКО в задании Actions (в репозиторий не коммитится).
Гонит ту же машину, что replay_1027 в tests/test_h7.py: the_whole_call(rig) с событиями уха и облака из фикстуры; проверки: тот же into_speech_of,
плюс tools/replay/contract.py (расхождение с журналом: журнала подсказок записи нет, поэтому метрики «открыты» - граница контроллера)."""
import json
import os
from pathlib import Path

import test_h3_tempo as T3
from test_h3_tempo import call, the_whole_call          # noqa: F401 - call is the fixture
from test_h7 import into_speech_of
from tools.replay import contract


def test_recorded_call(call, monkeypatch):
    fx = json.loads(Path(os.environ['REPLAY_FIXTURE']).read_text(encoding='utf-8'))
    monkeypatch.setattr(T3, 'CALL_2034', [tuple(r) for r in fx['cloud']])
    monkeypatch.setattr(T3, 'CALL_EAR', [tuple(r) for r in fx['ear']])
    rig = call(fast_text='on', max_auto_repeats=3)
    cues = the_whole_call(rig, job=lambda question: 'Ответ.', late=1.2, until=fx['until'])
    rig.fast.close()
    bad = into_speech_of(cues, fx['ear'])
    got = contract.run({'cues': []}, cues, [{'t': c[0]} for c in cues])
    Path(os.environ['REPLAY_SUMMARY']).write_text(json.dumps({'cues': len(cues), 'into_speech': len(bad), 'metrics_open': got['metrics_open'], 'closed': got['closed']}), encoding='utf-8')
    assert not bad, f'{len(bad)} cues over speech'
