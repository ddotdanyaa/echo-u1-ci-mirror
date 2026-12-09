# Сборка узлов очереди gh-aw из выбранных карточек (вызывает ghaw-submit-cards.yml: файл берётся с main, checkout m).
# Вынесено из workflow: строка run со ${{ }} не длиннее 21000 символов (GitHub: Exceeded max expression length).
# fac-183: до K разных карточек - один узел-пачка; вход - /tmp/sel.tsv (id, приоритет, node_key, путь карточки), выход - /tmp/graph_NNN.json и .tsv.
import glob, hashlib, json, sys
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
status, bycard = {}, {}
for p in glob.glob("queue/cards/*.json"):
    try: c = json.load(open(p, encoding="utf-8"))
    except Exception: continue
    status[c.get("card_id")] = c.get("status") or "ready"; bycard[c.get("card_id")] = c
prs = json.load(open("/tmp/prmap.json", encoding="utf-8")); st = json.load(open("/tmp/cardstate.json", encoding="utf-8"))
def dep_id(card, d):
    d = str(d).strip()
    if d.startswith(("ROW-", "PORT-")) or not card.get("source_row"): return d
    return "ROW-%s.%s" % (card["source_row"], d)
def merged(d):   # влит PR (свой или повтора .rN); карточки нет или снята; сделана без PR (already_done)
    if "MERGED" in prs.get(d, []): return True
    if d not in status or status[d] in ("done", "cancelled", "deferred"): return True
    return "done" in st.get(d, []) and not prs.get(d)
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import batch_cards   # fac-183: K и сборка пачек - один файл на main (.github/ghaw/batch_k, batch_cards.py)
RUNID = os.environ.get("RUNID", "0")
scope = {"resources": [{"host": "github.com", "repository": "ddotdanyaa/echo-u1-ci-mirror", "repository_id": "1461611779"}], "version": 1}
cj = lambda o: len(json.dumps(o, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode())
items, held = [], 0
for cid, pr, nk, path in rows:
    card = json.load(open(path, encoding="utf-8"))
    wait = [d for d in (dep_id(card, x) for x in card.get("dependencies") or []) if d != cid and not merged(d)]
    if wait:
        held += 1; print("ждёт слияния предшественников %s: %s" % (cid, ", ".join(wait))); continue
    one = {"card": card, "card_id": card.get("card_id"), "title": card.get("title"), "target": "claude/one"}
    if card.get("patch"): one["patch_path"] = card["patch"]   # ступень 0 исполнителя берёт готовый дифф (путь R, queue/port) из factory-gates
    # предел gh-aw на payload узла - 16384 канонических байт (resource_limit). Карточка больше предела роняла submit-graph всей пачки,
    # а запасная подача по одной в журнал очереди не попадала: 07.12 19:53-20:08 UTC ROW-U141.v2 держала всю подачу. Такая карточка - в триаж.
    psize = cj(dict(one, effect_contract={"outputs": [{"max": 1, "min": 1, "type": "create_pull_request"}], "version": 1}, resource_scope=scope))
    if psize > 16000:
        print("! %s: payload %d байт > предела gh-aw 16384 - в триаж payload_too_big" % (cid, psize))
        card["status"], card["triage"] = "deferred", "payload_too_big"
        json.dump(card, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        open("/tmp/triage.log", "a", encoding="utf-8").write("%s payload_too_big %d" % (cid, psize) + chr(10)); continue
    items.append({"id": cid, "pr": int(pr), "nk": nk, "path": path, "card": card, "one": one, "psize": cj(one),
                  "deps": {d for d in (dep_id(card, x) for x in card.get("dependencies") or []) if d != cid}})
def node(g, key, prio, fair, payload):
    wid = hashlib.sha256(json.dumps({"graph_id": g, "node_key": key}, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {"kind": "Work", "work_id": wid, "graph_id": g, "node_key": key, "pool": "echo", "priority": int(prio),
            "fairness_key": str(fair)[:128], "worker_profile": "ghaw-echo-worker", "payload": payload, "depends_on": []}
# G7 (09.12): карточки одного файла - по очереди: файл правит живая карточка очереди или карточка этого прохода - ждёт (подача идёт каждые 15 минут и по освобождению машины)
live = [bycard[c] for c, s in st.items() if "live" in s and c in bycard]
items, wait_file = batch_cards.hold_same_file(items, live)
for x in wait_file: held += 1; print("ждёт слияния соседа по файлу %s" % x["id"])
nodes = []   # (узел, [строки tsv карточек])
# fac-183: до K РАЗНЫХ карточек в одну заявку (одна машина, по ядру на карточку, по PR на карточку). Пачка из одной - прежняя нагрузка без bundle.
for batch in sorted(batch_cards.group_cards(items, run=RUNID), key=lambda b: min(x["pr"] for x in b)):
    ids = [x["id"] for x in batch]
    if len(batch) > 1:
        payload = {"bundle": [x["one"] for x in batch], "effect_contract": {"outputs": [{"max": len(batch), "min": 1, "type": "create_pull_request"}], "version": 1}, "resource_scope": scope}
        if cj(payload) <= 16000:
            print("пачка %d: %s" % (len(batch), " ".join(ids)))
            nodes.append((node("echo:" + ids[0], batch_cards.node_key(RUNID, ids), min(x["pr"] for x in batch), batch[0]["card"].get("source_row") or "", payload),
                          [(x["id"], str(x["pr"]), x["nk"], x["path"]) for x in batch]))
            continue
        print("! пачка %s больше предела payload - по одной" % " ".join(ids))
    for x in batch if len(batch) == 1 else sorted(batch, key=lambda y: y["pr"]):
        nodes.append((node("echo:" + x["id"], x["nk"], x["pr"], x["card"].get("source_row") or "",
                           dict(x["one"], effect_contract={"outputs": [{"max": 1, "min": 1, "type": "create_pull_request"}], "version": 1}, resource_scope=scope)),
                      [(x["id"], str(x["pr"]), x["nk"], x["path"])]))
for i in range(0, len(nodes), 256):
    part = nodes[i:i + 256]
    json.dump([n for n, _ in part], open("/tmp/graph_%03d.json" % (i // 256), "w", encoding="utf-8"), ensure_ascii=False)
    open("/tmp/graph_%03d.tsv" % (i // 256), "w", encoding="utf-8").write("".join("\t".join(r) + "\n" for _, rs in part for r in rs))
open("/tmp/held.txt", "w").write(str(held))
