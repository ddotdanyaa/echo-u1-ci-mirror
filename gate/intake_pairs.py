"""П10б: пул пар (модель, ключ) для приёма. Бесплатный лимит Google — 20 запросов в сутки на МОДЕЛЬ на КЛЮЧ
(замер run 47447017907, 05.12), поэтому узкое место — пары, а не очередь строк.
  dead   --dead dead.txt --pair I   пара ответила 429/503/лимитом — мёртвая до конца прогона
  build  --idx N --out pairs.json   список моделей берётся с раннера (имена не угадываются); пары = модели x ключи,
                                    начало списка сдвинуто на номер куска, в хвосте GigaChat (OpenAI-совместимый адрес).
  apply  --pairs pairs.json --dead dead.txt --row ROW --num N   пишет .taskmaster/config.json и печатает export-строки.
Ключи в stdout не печатаются; pairs.json лежит только на раннере.
"""
import argparse, json, os, re, sys, urllib.request, urllib.error

G = "https://generativelanguage.googleapis.com/v1beta"
GIGA = "https://api.aistudio.giga.chat/v1"


def call(url, key, bearer=False):
    h = {"Authorization": "Bearer " + key} if bearer else {"x-goog-api-key": key}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as x:
            return x.status, json.loads(x.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}


def build(idx, out, want):
    keys, seen = [], set()
    for n in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GOOGLE_API_KEY"):
        k = os.environ.get(n, "")
        if k and k not in seen:
            seen.add(k); keys.append((n, k))
    models = None
    for n, k in keys:
        st, d = call(G + "/models?pageSize=200", k)
        print("list", n, st)
        if st == 200:
            models = d.get("models", []); break
    gen = [m["name"].split("/", 1)[1] for m in (models or []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    bad = re.compile(r"image|tts|live|audio|embed|vision|robotics|computer|thinking-exp|customtools|learnlm|aqa|imagen|veo|pro")
    ver = lambda x: float((re.search(r"gemini-(\d+(?:\.\d+)?)", x) or [0, "0"])[1])
    cand = sorted([x for x in gen if re.match(r"gemini-.*flash", x) and not bad.search(x)], key=lambda x: (-ver(x), x))
    cand += [x for x in gen if x.startswith("gemma-4") and not bad.search(x)]
    if want and want != "auto":
        cand = [want] + [c for c in cand if c != want]
    print("модели (generateContent, с раннера):", cand)
    pairs = [{"provider": "google", "model": m, "key": k, "keyname": n} for m in cand for n, k in keys]
    r = idx % max(len(pairs), 1)
    pairs = pairs[r:] + pairs[:r]
    giga = []
    gk = os.environ.get("GIGACHAT_API_KEY", "")
    if gk:
        st, d = call(GIGA + "/models", gk, bearer=True)
        names = [m["id"] for m in d.get("data", [])] if st == 200 else []
        print("giga list", st, names)
        names = [x for x in names if not re.search(r"(?i)embed", x)]
        pick = next((x for x in names if "708" in x), None) or next((x for x in names if re.search(r"(?i)max", x)), None) or (names[0] if names else None)
        if pick:
            giga = [{"provider": "openai-compatible", "model": pick, "key": gk, "keyname": "GIGACHAT_API_KEY", "baseURL": GIGA}]
    pairs = giga + pairs  # GigaChat (около 1 500 запросов в час) раньше Gemini с суточным лимитом
    json.dump(pairs, open(out, "w", encoding="utf-8"))
    print("пар:", len(pairs), "(ключей Google:", len(keys), ")")
    return 0 if pairs else 3


def dead_set(f):
    try:
        return {int(x) for x in open(f, encoding="utf-8").read().split()}
    except OSError:
        return set()


def apply(pairs_f, dead_f, row, num):
    """Первая живая пара (мёртвые — те, что ответили 429/503/лимитом, — до конца прогона куска)."""
    pairs = json.load(open(pairs_f, encoding="utf-8"))
    alive = [i for i in range(len(pairs)) if i not in dead_set(dead_f)]
    if not alive:
        print("echo 'нет живых пар' >&2; false")
        return 3
    attempt = alive[0]
    p = pairs[attempt]
    def role(x, t):
        d = {"provider": x["provider"], "modelId": x["model"], "maxTokens": 16000, "temperature": t}
        if x.get("baseURL"): d["baseURL"] = x["baseURL"]
        return d
    cfg = {"models": {"main": role(p, 0.2), "research": role(p, 0.1), "fallback": role(p, 0.2)},
           "global": {"logLevel": "info", "debug": False, "defaultNumTasks": int(num), "defaultSubtasks": 4,
                      "defaultPriority": "medium", "projectName": row}}
    os.makedirs(".taskmaster", exist_ok=True)
    open(".taskmaster/config.json", "w", encoding="utf-8").write(json.dumps(cfg, indent=1))
    if p["provider"] == "google":
        print(f"export GOOGLE_API_KEY={p['key']} GEMINI_API_KEY={p['key']}")
    else:
        print(f"export OPENAI_COMPATIBLE_API_KEY={p['key']} OPENAI_API_KEY={p['key']}")
    print(f"export TM_PAIR={attempt}")
    print(f"echo 'пара {attempt}: {p['provider']} {p['model']} ключ {p['keyname']}; живых {len(alive)} из {len(pairs)}' >&2")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd")
    ap.add_argument("--idx", type=int, default=0); ap.add_argument("--out", default="pairs.json"); ap.add_argument("--want", default="auto")
    ap.add_argument("--pairs"); ap.add_argument("--dead", default="dead.txt"); ap.add_argument("--pair", type=int, default=-1); ap.add_argument("--row", default="echo"); ap.add_argument("--num", default="3")
    a = ap.parse_args()
    if a.cmd == "build":
        sys.exit(build(a.idx, a.out, a.want))
    if a.cmd == "dead":
        open(a.dead, "a", encoding="utf-8").write(f"{a.pair}\n"); sys.exit(0)
    sys.exit(apply(a.pairs, a.dead, a.row, a.num))
