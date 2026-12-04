"""П7: ДЫМОВОЙ шаг, НЕ повтор записи (решение 26). Сцена стенда tools/replay/stand.py по сиду из хэша звука. Запускать из корня дерева кандидата (cwd), `python -I -X utf8`.
Готового повтора записанного ЗВУКА нет: stand.py (tools/replay) берёт на вход seed и сам делает слушателя, ухо и облако; timeline.jsonl
записи хранит только события рекордера (open/channel/gap/close), текста и решений в нём нет. Здесь seed = sha256 звука, длина = длина записи.
«Прошёл» = stand.run без нарушений A0-A9 и без падения цепочки (check(out) пуст). В журнал: только числа."""
import argparse, hashlib, json, sys, wave
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument('--mic', required=True)
ap.add_argument('--timeline', required=True)
a = ap.parse_args()
raw = Path(a.mic).read_bytes()
if len(raw) <= 44 or not Path(a.timeline).read_text(encoding='utf-8').strip():
    sys.exit('empty recording')
seconds = (len(raw) - 44) / 48000.0                       # 24 кГц, 16 бит, моно; заголовок рекордера может быть с размером 0
seed = int(hashlib.sha256(raw).hexdigest()[:8], 16)
root = Path.cwd()
sys.path[:0] = [str(root), str(root / 'tests')]           # -I не добавляет ни cwd, ни PYTHONPATH
from tools.replay import stand                            # noqa: E402
out = stand.run(seed, length=max(seconds, 5.0))
bad = [v[0] for v in out.violations]
print(json.dumps({'seed': seed, 'seconds': round(seconds, 1), 'violations': len(bad), 'kinds': sorted(set(bad)), 'crash': bool(getattr(out, 'crash', ''))}))
sys.exit(1 if bad or getattr(out, 'crash', '') else 0)
