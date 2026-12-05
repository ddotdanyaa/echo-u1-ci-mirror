"""Соседние тесты: тесты, которые доходят до изменённых файлов кода по цепочке импортов (напрямую или через другие модули и помощники тестов), до неподвижной точки.
Использование: neighbors.py <tree> <test_file>... -- <changed_code_file>... -> по строке на файл теста (кроме тестов карточки), по возрастанию расстояния по импортам. Числового потолка нет.
Граф: ast-разбор импортов всех .py дерева (абсолютные, относительные, `from pkg import name`, голые имена помощников из tests/) + готовая библиотека grimp (движок import-linter),
если она установлена: её рёбра добавляются к графу. Нет grimp - остаётся ast-граф.
Дополнительно всегда: тесты, читающие исходники пакета (обход дерева + упоминание каталога изменённого пакета), расстояние 0.5."""
import ast, os, subprocess, sys
from collections import defaultdict, deque

tree = sys.argv[1]; i = sys.argv.index("--"); mine = set(sys.argv[2:i]); changed = [c for c in sys.argv[i + 1:] if c.endswith(".py")]
os.chdir(tree)
files = [f for f in subprocess.run(["git", "ls-files", "*.py"], capture_output=True, text=True, encoding="utf8").stdout.split()]
fileset = set(files)

def dotted(path):
    parts = path[:-3].split("/")
    if parts[-1] == "__init__": parts = parts[:-1]
    return ".".join(parts)

by_dotted = {dotted(f): f for f in files}
by_base = defaultdict(list)
for f in files: by_base[os.path.basename(f)[:-3]].append(f)

def resolve(name, here):
    """имя модуля из импорта -> файлы дерева (сначала точное и по префиксам, затем голое имя помощника рядом или в tests/)"""
    out = []
    parts = name.split(".")
    for n in range(len(parts), 0, -1):
        cand = ".".join(parts[:n])
        if cand in by_dotted: out.append(by_dotted[cand]); break
    if not out:
        base = parts[-1] if len(parts) == 1 else None
        if base and base in by_base:
            near = [f for f in by_base[base] if os.path.dirname(f) == os.path.dirname(here)] or [f for f in by_base[base] if f.startswith("tests/")]
            out = near[:1]
    return out

edges = defaultdict(set)    # файл -> файлы, которые он импортирует
for f in files:
    try: mod = ast.parse(open(f, encoding="utf8", errors="replace").read())
    except (SyntaxError, ValueError): continue
    pkg = dotted(f).split(".")
    if not f.endswith("__init__.py"): pkg = pkg[:-1]
    for node in ast.walk(mod):
        names = []
        if isinstance(node, ast.Import): names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level: base = ".".join(pkg[:len(pkg) - node.level + 1] + ([node.module] if node.module else []))
            else: base = node.module or ""
            names = [base] + [f"{base}.{a.name}" if base else a.name for a in node.names]
        for n in names:
            for g in resolve(n, f):
                if g != f: edges[f].add(g)

# граф grimp: те же внутренние пакеты, рёбра добавляются (не заменяют)
try:
    import grimp
    pkgs = sorted({f.split("/")[0] for f in files if "/" in f and f.split("/")[0] != "tests" and f"{f.split('/')[0]}/__init__.py" in fileset})
    if pkgs:
        sys.path.insert(0, os.getcwd())
        g = grimp.build_graph(*pkgs, include_external_packages=False)
        for m in g.modules:
            src = by_dotted.get(m)
            if not src: continue
            for u in g.find_modules_that_directly_import(m):
                dst = by_dotted.get(u)
                if dst and dst != src: edges[dst].add(src)
        print(f"grimp: {len(g.modules)} модулей в {pkgs}", file=sys.stderr)
except Exception as ex:    # noqa: BLE001 - нет библиотеки или пакет не импортируется: остаётся ast-граф
    print(f"grimp недоступен: {type(ex).__name__}: {str(ex)[:100]}", file=sys.stderr)

users = defaultdict(set)
for f, deps in edges.items():
    for d in deps: users[d].add(f)

dist = {c: 0 for c in changed if c in fileset}
q = deque(dist)
while q:
    cur = q.popleft()
    for u in users[cur]:
        if u not in dist: dist[u] = dist[cur] + 1; q.append(u)

def is_test(f):
    b = os.path.basename(f)
    return f.startswith("tests/") and (b.startswith("test_") or b.endswith("_test.py")) and f not in mine

# второй класс: тесты, которые читают ИСХОДНИКИ пакета, а не импортируют его (обход дерева + упоминание каталога пакета или файла); правило, не список имён
import re
WALK = re.compile(r"\b(rglob|glob|os\.walk|iterdir|listdir|scandir|read_text|read_bytes|ast\.parse|inspect\.getsource)\b|\bopen\(")
pkgdirs = {c.split("/")[0] for c in changed if "/" in c and not c.startswith("tests/")}
stems = {os.path.basename(c)[:-3] for c in changed if not c.startswith("tests/")}
readers = set()
for f in files:
    if not is_test(f) or f in dist: continue
    try: txt = open(f, encoding="utf8", errors="replace").read()
    except OSError: continue
    sep = r"[\"'/\\]"
    if WALK.search(txt) and (any(re.search(sep + re.escape(d) + sep, txt) for d in pkgdirs) or any(re.search(sep + re.escape(m) + r"\.py", txt) for m in stems)):
        readers.add(f)
for f in readers: dist[f] = 0.5
near = {os.path.dirname(t) for t in mine}
sel = sorted((f for f in dist if is_test(f)), key=lambda f: (dist[f], os.path.dirname(f) not in near, f))
print(f"соседи: изменённых {len(dist) and len([c for c in changed if c in fileset])}, достижимых файлов {len(dist)}, тестов {len(sel)}, макс. расстояние {max([dist[f] for f in sel], default=0)}", file=sys.stderr)
print("\n".join(sel))
