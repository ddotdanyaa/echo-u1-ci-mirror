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
keep = ("id", "order", "source", "affected_tests", "code_files", "test_files_added", "group", "note", "narrow_tests", "missing", "status", "passes", "tier_final", "requires", "neighbors", "source_row")
ready_json = {k: res[k] for k in keep if k in res}
files = {f"{ready}/{cid}.json": json.dumps(ready_json, ensure_ascii=False, indent=1) + "\n", f"{ready}/{cid}.patch": open(f"{out}/{cid}.patch", encoding="utf8", newline="").read().replace("\r\n", "\n")}
for att in range(5):
    try:
        head = gh(f"repos/{R}/git/ref/heads/{ref}")["object"]["sha"]
        base = gh(f"repos/{R}/git/commits/{head}")["tree"]["sha"]
        tree = []
        for p, c in files.items():
            b = gh(f"repos/{R}/git/blobs", "-f", "encoding=base64", "-f", "content=" + base64.b64encode(c.encode("utf8")).decode())
            tree.append({"path": p, "mode": "100644", "type": "blob", "sha": b["sha"]})
        t = gh(f"repos/{R}/git/trees", "--input", "-", inp=json.dumps({"base_tree": base, "tree": tree}))
        c = gh(f"repos/{R}/git/commits", "--input", "-", inp=json.dumps({"message": f"{ready}: {cid} (aider-worker: {res.get('source')}, narrow tests green)", "tree": t["sha"], "parents": [head]}))
        gh(f"repos/{R}/git/refs/heads/{ref}", "-X", "PATCH", "-f", "sha=" + c["sha"])
        print(f"published {ready}/{cid} -> {ref} {c['sha']}"); sys.exit(0)
    except RuntimeError as ex:
        print("retry", att, str(ex)[:200]); time.sleep(2 + att)
print("::error::sig=infra:publish_failed"); sys.exit(1)
