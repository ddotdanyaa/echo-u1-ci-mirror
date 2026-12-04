"""П7: один звонок матрицы. Проверяет файлы (размер > 0, WAV-заголовок, sha256 из манифеста), запускает команду повтора и
пишет результат `<out>/<call>.json`. Записи не печатаются и не копируются; вывод команды повтора в журнал не идёт.
Нет команды повтора (REPLAY_CMD пусто) - результат ok=false: красный, а не пропуск.
Команда повтора: шаблон с {mic} и {timeline}; код 0 = звонок обработан. Её вывод уходит в файл рядом и не публикуется."""
import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def check(call, rec, manifest):
    entry = next((c for c in manifest['calls'] if c['id'] == call), None)
    mic = Path(rec) / f'{call}.mic.wav'
    tl = Path(rec) / f'{call}.timeline.jsonl'
    if entry is None:
        return None, 'not_in_manifest', {}
    if not mic.is_file() or mic.stat().st_size <= 0:
        return None, 'mic_empty_or_missing', {}
    with open(mic, 'rb') as f:
        head = f.read(12)
    if head[:4] != b'RIFF' or head[8:12] != b'WAVE':
        return None, 'not_wav', {}
    h = sha256(mic)
    info = {'mic_sha256': h, 'mic_bytes': mic.stat().st_size}
    if h != entry['mic_sha256']:
        return None, 'sha_mismatch', info
    if not tl.is_file():
        return None, 'timeline_missing', info
    return (mic, tl), '', info


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--call', required=True)
    ap.add_argument('--rec', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--sha', default='')
    a = ap.parse_args(argv)
    manifest = json.loads(Path(a.manifest).read_text(encoding='utf-8'))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    files, why, info = check(a.call, a.rec, manifest)
    res = {'call': a.call, 'ok': False, 'why': why, 'sha': a.sha, **info}
    if files:
        cmd = os.environ.get('REPLAY_CMD', '').strip()
        if not cmd:
            res['why'] = 'no_replay_cmd'
        else:
            argv_ = [x.format(mic=str(files[0]), timeline=str(files[1])) for x in shlex.split(cmd)]
            log = Path(a.out) / f'{a.call}.replay.log'      # не публикуется
            with open(log, 'wb') as lf:
                try:
                    code = subprocess.run(argv_, stdout=lf, stderr=subprocess.STDOUT, timeout=int(os.environ.get('REPLAY_TIMEOUT_S', '900'))).returncode
                except subprocess.TimeoutExpired:
                    code = 124
            res.update(ok=(code == 0), why='' if code == 0 else f'exit_{code}', code=code)
            try:                                    # последняя строка вывода команды - только числа (JSON-объект); текста там быть не должно
                last = log.read_text(encoding='utf-8', errors='replace').strip().splitlines()[-1]
                detail = json.loads(last)
                res['detail'] = {k: v for k, v in detail.items() if isinstance(v, (int, float, bool))}
            except (OSError, ValueError, IndexError):
                pass
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / f'{a.call}.json').write_text(json.dumps(res, sort_keys=True), encoding='utf-8')
    print(f'call {a.call[:6]} ok={res["ok"]} why={res["why"]} detail={res.get("detail", {})}')
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
