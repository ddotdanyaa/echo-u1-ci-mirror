"""П7: сводка итогов матрицы повтора 14 звонков.

Вход: каталог с результатами по звонкам (`<call>.json`, пишет run_call.py) и манифест записей (manifest.json).
Выход: одна строка итога в stdout, файл метки (--label-out), код 0 (зелёный) / 1 (красный) / 2 (неверный вызов).
Красный, если: ворота (gitleaks) не прошли; в манифесте не ровно N звонков; у какого-то звонка нет результата
(пропало задание матрицы); результат не ok; хэш записи в результате не равен манифесту; лишние результаты.
Вторая метрика (--base): число подсказок по звонку против базы (итог повтора родительского дерева, файл replay_base/<s12>.json = метка этого же скрипта,
либо список таких меток - несколько прогонов одного дерева). Красный `cues_dropped:<id6>:<было>-><стало>`, если подсказок стало меньше, чем в самом малом прогоне базы
(шум = разброс между прогонами базы; одна метка в базе = порог «любое падение в звонке, где в базе подсказки были»). Красный `into_speech:<id6>:<n>` - подсказки поверх речи (первая метрика).
Нулевое число звонков никогда не зелёное. В вывод идут только числа и короткие метки, содержимое записей не читается.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def cues_of(r):
    """Число подсказок и подсказок поверх речи из результата звонка (run_call.py кладёт числа из последней строки run_one.py в detail)."""
    d = r.get('detail') or {}
    c, i = d.get('cues'), d.get('into_speech')
    return (c if isinstance(c, int) and not isinstance(c, bool) else None), (i if isinstance(i, int) and not isinstance(i, bool) else None)


def base_floor(bases):
    """bases: список меток (или одна). -> {id: наименьшее число подсказок среди прогонов базы}."""
    floor = {}
    for b in bases:
        for cid, v in ((b.get('replay14') or b).get('calls') or {}).items():
            if isinstance(v.get('cues'), int):
                floor[cid] = min(floor.get(cid, v['cues']), v['cues'])
    return floor


def evaluate(manifest, results, expected, gate='success', bases=None):
    """-> (verdict, n_processed, n_ok, reasons). manifest: список {id, mic_sha256, mic_bytes}; results: {id: dict}.
    bases: None - второй метрики нет; список меток базы - сверка числа подсказок по звонкам."""
    reasons = []
    floor = base_floor(bases) if bases is not None else None
    if bases is not None and not floor:
        reasons.append('base:empty')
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
        cues, into = cues_of(r)
        if into:
            reasons.append(f'into_speech:{str(cid)[:6]}:{into}')
        if floor is not None and r.get('ok') is True and floor.get(cid, 0) > 0:
            if cues is None:
                reasons.append(f'cues_unknown:{str(cid)[:6]}')
            elif cues < floor[cid]:
                reasons.append(f'cues_dropped:{str(cid)[:6]}:{floor[cid]}->{cues}')
        if r.get('ok') is not True:
            if into:
                continue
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
        if not any(x.startswith(('missing', 'failed', 'hash', 'manifest', 'gate', 'into_speech', 'cues_', 'base')) for x in reasons):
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
    ap.add_argument('--base', default='', help='файл базы replay_base/<s12>.json (метка или список меток); нет файла = красный base:missing')
    a = ap.parse_args(argv)
    try:
        raw = Path(a.manifest).read_bytes()
        manifest = json.loads(raw.decode('utf-8'))['calls']
        mh = hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, KeyError):
        manifest, mh = [], ''
    if a.only:
        manifest = [c for c in manifest if c.get('id') == a.only]
    results = load_results(a.results)
    bases, base_missing = None, False
    if a.base:
        try:
            raw_b = json.loads(Path(a.base).read_text(encoding='utf-8'))
            bases = raw_b if isinstance(raw_b, list) else [raw_b]
        except (OSError, ValueError):
            bases, base_missing = [], True
    verdict, processed, n_ok, reasons = evaluate(manifest, results, a.expected, a.gate, bases)
    if base_missing:
        reasons = [x for x in reasons if x != 'base:empty'] + ['base:missing']
        verdict = 'red'
    calls = {}
    for cid, r in results.items():
        cues, into = cues_of(r)
        if cues is not None:
            calls[cid] = {'cues': cues, 'into_speech': into if into is not None else 0}
    label = {'replay14': {
        'sha': a.sha, 'run_id': a.run_id, 'verdict': verdict, 'n_expected': a.expected, 'n_processed': processed,
        'n_ok': n_ok, 'calls': calls, 'base': a.base, 'manifest_sha256': mh, 'reasons': reasons[:20],
        'at': a.at or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}}
    if a.label_out:
        Path(a.label_out).write_text(json.dumps(label, ensure_ascii=False, sort_keys=True) + '\n', encoding='utf-8')
    print(f'обработано {n_ok} из {a.expected}' + ('' if verdict == 'green' else f' - КРАСНЫЙ ({"; ".join(reasons[:6])})'))
    return 0 if verdict == 'green' else 1


if __name__ == '__main__':
    sys.exit(main())
