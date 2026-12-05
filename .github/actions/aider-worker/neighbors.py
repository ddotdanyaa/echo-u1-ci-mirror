"""Соседние узкие тесты: тесты, которые импортируют изменённые файлы кода (кроме тестов карточки). Использование: neighbors.py <tree> <test_file>... -- <changed_code_file>... -> по строке на файл, не больше 10."""
import os, re, subprocess, sys
tree = sys.argv[1]; i = sys.argv.index("--"); mine = set(sys.argv[2:i]); changed = sys.argv[i + 1:]
os.chdir(tree)
found = {}
for f in changed:
    if not f.endswith(".py") or f.startswith("tests/"): continue
    mod = os.path.basename(f)[:-3]
    pat = rf"(from|import)\s+[\w.]*\b{re.escape(mod)}\b"
    for t in subprocess.run(["git", "grep", "-l", "-E", pat, "--", "tests/**/*.py", "tests/*.py"], capture_output=True, text=True, encoding="utf8").stdout.split():
        if t not in mine and os.path.basename(t).startswith("test_"): found[t] = found.get(t, 0) + 1
near = [os.path.dirname(t) for t in mine]
order = sorted(found, key=lambda t: (-(os.path.dirname(t) in near), -found[t], t))
print("\n".join(order[:10]))
