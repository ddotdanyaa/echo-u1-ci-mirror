"""П7: сводка итогов матрицы повтора 14 звонков.

Вход: каталог с результатами по звонкам (`<call>.json`, пишет run_call.py) и манифест записей (manifest.json).
Выход: одна строка итога в stdout, файл метки (--label-out), код 0 (зелёный) / 1 (красный) / 2 (неверный вызов).
Красный, если: ворота (gitleaks) не прошли; в манифесте не ровно N звонков; у какого-то звонка нет результата
(пропало задание матрицы); результат не ok; хэш записи в результате не равен манифесту; лишние результаты.
Нулевое число звонков никогда не зелёное. В вывод идут только числа и короткие метки, содержимое записей не читается.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def evaluate(manifest, results, expected, gate='success'):
    """-> (verdict, n_processed, n_ok, reasons). manifest: список {id, mic_sha256, mic_bytes}; results: {id: dict}."""
    reasons = []
    ids = [c.get('id') for c in manifest]
    if gate != 'success':
        reasons.append(f'gate:{gate}')
    if len(ids) != expected or len(set(ids)) != len(ids):
        reasons.append(f'manifest:{len(set(ids))}_unique_of_{len(ids)}_expected_{expected}')
    n_ok = 0
    processed = 0
    for c in manifest:
        cid = c.get('id')
        r = results.get(cid)
        if r is None:
            reasons.append(f'missing:{str(cid)[:6]}')
            continue
        processed += 1
        if r.get('ok') is not True:
            reasons.append(f'failed:{str(cid)[:6]}:{str(r.get("why", "?"))[:40]}')
            continue
        if r.get('mic_sha256') != c.get('mic_sha256') or int(r.get('mic_bytes', 0)) <= 0:
            reasons.append(f'hash:{str(cid)[:6]}')
            continue
        n_ok += 1
    extra = sorted(set(results) - set(ids))
    if extra:
        reasons.append(f'extra:{len(extra)}')
    if expected <= 0 or n_ok != expected:
        if not any(x.startswith(('missing', 'failed', 'hash', 'manifest', 'gate')) for x in reasons):
            reasons.append(f'ok:{n_ok}_of_{expected}')
    verdict = 'green' if (not reasons and n_ok == expected and expected > 0) else 'red'
    return verdict, processed, n_ok, reasons


def load_results(folder):
    out = {}
    for p in sorted(Path(folder).glob('*.json')) if folder and Path(folder).is_dir() else []:
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
            out[str(d.get('call', p.stem))] = d
        except (OSError, ValueError):
            out[p.stem] = {'ok': False, 'why': 'unreadable'}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--results', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--expected', type=int, default=14)
    ap.add_argument('--gate', default='success', help='итог шага prepare (gitleaks и скачивание): success или иное = красный')
    ap.add_argument('--only', default='', help='проба одного звонка: манифест сужается до него')
    ap.add_argument('--sha', default='')
    ap.add_argument('--run-id', default='')
    ap.add_argument('--label-out', default='')
    ap.add_argument('--at', default='')
    a = ap.parse_args(argv)
    try:
        raw = Path(a.manifest).read_bytes()
        manifest = json.loads(raw.decode('utf-8'))['calls']
        mh = hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, KeyError):
        manifest, mh = [], ''
    if a.only:
        manifest = [c for c in manifest if c.get('id') == a.only]
    verdict, processed, n_ok, reasons = evaluate(manifest, load_results(a.results), a.expected, a.gate)
    label = {'replay14': {
        'sha': a.sha, 'run_id': a.run_id, 'verdict': verdict, 'n_expected': a.expected, 'n_processed': processed,
        'n_ok': n_ok, 'manifest_sha256': mh, 'reasons': reasons[:20],
        'at': a.at or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}}
    if a.label_out:
        Path(a.label_out).write_text(json.dumps(label, ensure_ascii=False, sort_keys=True) + '\n', encoding='utf-8')
    print(f'обработано {n_ok} из {a.expected}' + ('' if verdict == 'green' else f' - КРАСНЫЙ ({"; ".join(reasons[:6])})'))
    return 0 if verdict == 'green' else 1


if __name__ == '__main__':
    sys.exit(main())
