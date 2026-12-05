"""Что показать Aider: --read (conftest по пути теста, локальные помощники теста, файлы, где определены недостающие имена) и кандидаты на правку (когда у карточки нет code_files).
Использование: context.py --tree T --tests a.py b.py [--missing missing.json] [--card card.json] -> JSON {read:[], edit:[]}. Только стандартная библиотека + git."""
import argparse, json, os, re, subprocess

ap = argparse.ArgumentParser()
ap.add_argument("--tree", required=True); ap.add_argument("--tests", nargs="*", default=[]); ap.add_argument("--missing", default="")
ap.add_argument("--card", default=""); ap.add_argument("--want-edit", action="store_true")
a = ap.parse_args()
os.chdir(a.tree)
files = subprocess.run(["git", "ls-files", "*.py"], capture_output=True, text=True, encoding="utf8").stdout.split()
byname = {}
for f in files: byname.setdefault(os.path.basename(f)[:-3], []).append(f)
read, budget, imp = [], 220_000, []
def put(f):
    global budget
    if f in read or not os.path.isfile(f): return
    n = os.path.getsize(f)
    if n > 120_000 or n > budget: return
    read.append(f); budget -= n
for t in a.tests:
    d = os.path.dirname(t)
    while True:
        put(os.path.join(d, "conftest.py") if d else "conftest.py")
        if not d: break
        d = os.path.dirname(d)
    if not os.path.isfile(t): continue
    src = open(t, encoding="utf8", errors="replace").read()
    for m in re.finditer(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M):
        mod = m.group(1)
        base = mod.split(".")[-1]
        if mod.startswith(("echo_sync.", "toyproj.")) or mod in byname:
            c = [f for f in byname.get(base, []) if (f.startswith("tests/") or mod.split(".")[0] in f)]
            for f in c[:1]:
                put(f)
                if not f.startswith("tests/") and f not in imp: imp.append(f)
miss = json.load(open(a.missing)).get("missing", []) if a.missing and os.path.isfile(a.missing) else []
for item in miss:
    name = item.split(":")[-1].split(".")[-1]
    if not re.fullmatch(r"\w{3,}", name): continue
    out = subprocess.run(["git", "grep", "-l", "-E", rf"(def|class) {name}\b|^{name} *=", "--", "*.py"], capture_output=True, text=True, encoding="utf8").stdout.split()
    for f in out[:2]: put(f)
edit = []
if a.want_edit and a.card and os.path.isfile(a.card):
    c = json.load(open(a.card, encoding="utf8"))
    text = "\n".join(str(c.get(k) or "") for k in ("title", "description", "details", "testStrategy"))
    toks = set(re.findall(r"`([^`\n]{4,60})`", text)) | set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]{6,})\b", text))
    score = {}
    for tk in list(toks)[:40]:
        out = subprocess.run(["git", "grep", "-l", "-F", tk, "--", "*.py", ":(exclude)tests/**"], capture_output=True, text=True, encoding="utf8").stdout.split()
        if 0 < len(out) <= 12:
            for f in out: score[f] = score.get(f, 0) + 1
    edit = [f for f, _ in sorted(score.items(), key=lambda x: -x[1])][:3]
if a.want_edit:  # плюс модули кода, которые импортирует сам тест
    edit = list(dict.fromkeys(edit + imp[:3]))[:5]
print(json.dumps({"read": read, "edit": edit}, ensure_ascii=False))
