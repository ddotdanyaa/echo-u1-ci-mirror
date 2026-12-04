"""П7: повтор ОДНОЙ записанной звонка. cwd = корень дерева кандидата, запуск `python -I -X utf8`.
mic.wav -> Vosk (stt.py) -> фикстура в формате tests/fixtures/call_1027_replay.json (ear: onset, offset, at, text; cloud: ustart/user) ->
та же машина, что гонит этот файл в tests/test_h7.py (the_whole_call из test_h3_tempo), драйвер test_replay_recorded.py.
«Прошёл» = pytest драйвера зелёный (ни одной подсказки поверх речи, цепочка не упала). Текст разговора никуда не печатается."""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import stt                                                  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--mic', required=True)
ap.add_argument('--timeline', required=True)
a = ap.parse_args()
t0 = stt.call_clock_start(a.timeline)
segs = [(t0 + on, t0 + off, text) for on, off, text in stt.transcribe(a.mic, os.environ['VOSK_MODEL_DIR'])]
if not segs:
    print(json.dumps({'utterances': 0, 'pytest_exit': -1, 'no_speech': 1}))
    sys.exit(1)
EAR_LAG, CLOUD_LAG = 0.5, 1.0        # допущение: когда текст уха и финал облака приходят после конца реплики (в записи их нет); К4 - замер по фикстуре 1027
cloud = [row for n, (on, off, text) in enumerate(segs) for row in ((on, 'ustart', f'u{n}', ''), (off + CLOUD_LAG, 'user', f'u{n}', text))]
fx = {'source': 'recorded', 'ear': [(on, off, off + EAR_LAG, text) for on, off, text in segs], 'cloud': sorted(cloud), 'until': segs[-1][1] + CLOUD_LAG + 20.0}
work = Path(os.environ.get('RUNNER_TEMP', '.')) / 'replay_work'
work.mkdir(parents=True, exist_ok=True)
(work / 'fixture.json').write_text(json.dumps(fx, ensure_ascii=False), encoding='utf-8')
shutil.copy(here / 'test_replay_recorded.py', Path('tests') / 'test_replay_recorded.py')
env = dict(os.environ, REPLAY_FIXTURE=str(work / 'fixture.json'), REPLAY_SUMMARY=str(work / 'summary.json'))
with open(work / 'pytest.log', 'wb') as log:                # журнал на машине, наружу не идёт
    code = subprocess.run([sys.executable, '-m', 'pytest', 'tests/test_replay_recorded.py', '-p', 'no:cacheprovider', '-q', '--tb=no'], env=env, stdout=log, stderr=subprocess.STDOUT).returncode
print(json.dumps({'utterances': len(segs), 'pytest_exit': code, **(json.loads((work / 'summary.json').read_text()) if (work / 'summary.json').exists() else {})}))
sys.exit(code)
