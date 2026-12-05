"""Решение «в ready» - здесь, один раз, в конце действия: <ID>.patch и <ID>.json в <ready_dir> ветки <ref> зеркала. Точечный коммит через API, без force; non-fast-forward - перечитать и повторить.
Окружение: GH_TOKEN (токен задания с contents: write), GITHUB_REPOSITORY. Аргументы: out_dir card_id ready_dir ref."""
import base64, json, os, subprocess, sys, time
out, cid, ready, ref = sys.argv[1:5]
R = os.environ["GITHUB_REPOSITORY"]
def gh(*a, inp=None):
    r = subprocess.run(["gh", "api", *a], capture_output=True, text=True, input=inp, encoding="utf8")
    if r.returncode: raise RuntimeError(r.stderr[:300].replace(os.environ.get("GH_TOKEN", "x"), "***"))
    return json.loads(r.stdout) if r.stdout.strip() else {}
res = json.load(open(f"{out}/{cid}.json", encoding="utf8"))
keep = ("id", "order", "source", "affected_tests", "code_files", "test_files_added", "group", "note", "narrow_tests", "missing", "status", "passes", "tier_final", "requires", "neighbors", "source_row", "test_patch")
NL = chr(10)
def lf(path):
    return open(path, encoding="utf8", newline="").read().replace(chr(13) + NL, NL)
if res.get("status") == "ready":
    ready_json = {k: res[k] for k in keep if k in res}
    files = {f"{ready}/{cid}.json": json.dumps(ready_json, ensure_ascii=False, indent=1) + NL, f"{ready}/{cid}.patch": lf(f"{out}/{cid}.patch")}
else:  # red | regression | already_done: не в ready, причина - в <родитель ready_dir>/hold/<ID>.json (патч, если он есть, рядом)
    hold = ready.rsplit("/", 1)[0] + "/hold"
    hj = dict(res); hj["hold_reason"] = res.get("reason") or res.get("status")
    files = {f"{hold}/{cid}.json": json.dumps(hj, ensure_ascii=False, indent=1) + NL}
    pp = f"{out}/{cid}.patch"
    if os.path.isfile(pp) and os.path.getsize(pp) > 0 and res.get("status") != "already_done":
        files[f"{hold}/{cid}.patch"] = lf(pp)
    ready = hold
# тест-контракт карточки (красный на базе по верной причине): <родитель ready_dir>/contracts/<ID>.test.patch и поле test_patch в карточке queue/cards/<ID>.json
cdir = ready.rsplit("/", 1)[0] if "/hold" not in ready else ready.rsplit("/", 1)[0]
tp = f"{out}/{cid}.test.patch"
contract_path = None
if res.get("contract") == "right" and os.path.isfile(tp) and os.path.getsize(tp) > 0:
    contract_path = f"{cdir}/contracts/{cid}.test.patch"
    files[contract_path] = lf(tp)
    for k in list(files):
        if k.endswith(f"/{cid}.json") and "/contracts/" not in k:
            d = json.loads(files[k]); d["test_patch"] = contract_path; files[k] = json.dumps(d, ensure_ascii=False, indent=1) + NL
for att in range(5):
    try:
        head = gh(f"repos/{R}/git/ref/heads/{ref}")["object"]["sha"]
        base = gh(f"repos/{R}/git/commits/{head}")["tree"]["sha"]
        tree = []
        if contract_path:   # поле test_patch в самой карточке (если она в queue/cards)
            try:
                cur = gh(f"repos/{R}/contents/{cdir}/cards/{cid}.json?ref={ref}")
                cj = json.loads(base64.b64decode(cur["content"]).decode("utf8")); cj["test_patch"] = contract_path
                files[f"{cdir}/cards/{cid}.json"] = json.dumps(cj, ensure_ascii=False, indent=1) + NL
            except RuntimeError: pass
        for p, c in files.items():
            b = gh(f"repos/{R}/git/blobs", "--input", "-", inp=json.dumps({"encoding": "base64", "content": base64.b64encode(c.encode("utf8")).decode()}))
            tree.append({"path": p, "mode": "100644", "type": "blob", "sha": b["sha"]})
        t = gh(f"repos/{R}/git/trees", "--input", "-", inp=json.dumps({"base_tree": base, "tree": tree}))
        c = gh(f"repos/{R}/git/commits", "--input", "-", inp=json.dumps({"message": f"{ready}: {cid} (aider-worker: {res.get('source')}, narrow tests green)", "tree": t["sha"], "parents": [head]}))
        gh(f"repos/{R}/git/refs/heads/{ref}", "-X", "PATCH", "-f", "sha=" + c["sha"])
        print(f"published {ready}/{cid} -> {ref} {c['sha']}"); sys.exit(0)
    except RuntimeError as ex:
        print("retry", att, str(ex)[:200]); time.sleep(2 + att)
print("::error::sig=infra:publish_failed"); sys.exit(1)
