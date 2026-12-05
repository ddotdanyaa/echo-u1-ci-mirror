"""Классификатор красного: вывод pytest -> подпись, число красных, список недостающих имён. Только стандартная библиотека.
Использование: classify.py <pytest.out> > json. missing: 'module.name' (ImportError), 'fixture:имя', 'name:имя' (NameError), 'attr:объект.имя' (AttributeError), 'module:имя' (ModuleNotFoundError)."""
import json, re, sys

text = open(sys.argv[1], encoding="utf8", errors="replace").read() if len(sys.argv) > 1 else sys.stdin.read()
missing, sigs = [], []
def add(sig, name):
    if sig not in sigs: sigs.append(sig)
    if name and name not in missing: missing.append(name)
for m in re.finditer(r"ImportError: cannot import name '([\w]+)' from '([\w.]+)'", text): add("ImportError", f"{m.group(2)}.{m.group(1)}")
for m in re.finditer(r"ModuleNotFoundError: No module named '([\w.]+)'", text): add("ModuleNotFoundError", f"module:{m.group(1)}")
for m in re.finditer(r"fixture '([\w]+)' not found", text): add("fixture", f"fixture:{m.group(1)}")
for m in re.finditer(r"NameError: name '([\w]+)' is not defined", text): add("NameError", f"name:{m.group(1)}")
for m in re.finditer(r"AttributeError: module '([\w.]+)' has no attribute '([\w]+)'", text): add("AttributeError", f"{m.group(1)}.{m.group(2)}")
for m in re.finditer(r"AttributeError: '([\w]+)' object has no attribute '([\w]+)'", text): add("AttributeError", f"attr:{m.group(1)}.{m.group(2)}")
if re.search(r"^E\s+(Assertion|assert )", text, re.M): sigs.append("assert") if "assert" not in sigs else None
tail = [l for l in text.strip().splitlines() if l.strip()][-1:] or [""]
failed = sum(int(x) for x in re.findall(r"(\d+) failed", tail[0]))
errors = sum(int(x) for x in re.findall(r"(\d+) errors?", tail[0]))
passed = sum(int(x) for x in re.findall(r"(\d+) passed", tail[0]))
no_tests = bool(re.search(r"no tests ran|collected 0 items", text)) and not (failed or errors or passed)
red = failed + errors
if not red and not passed and not no_tests and "Interrupted" in text: red = 1
print(json.dumps({"signature": ("ok" if not red and passed else "no_tests" if no_tests else (sigs[0] if sigs else "assert")), "signatures": sigs, "missing": missing[:40],
                  "red": red, "passed": passed, "summary": tail[0][:200]}, ensure_ascii=False))
