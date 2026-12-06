# Модули echo_sync, которые импортирует тест карточки, -> файлы правки для шага кода исполнителя (ghaw-echo-worker.md).
# Есть файл модуля - он; есть пакет - его __init__.py; нет файла, но есть папка-родитель - путь нового модуля (Aider создаст).
# Плюс пути файлов строкой в тесте ("scripts/x.txt" или ROOT / "scripts" / "x.txt") в папках правки: 06.12 карточка H31-11.1.1
# проверяла scripts/known_red.txt, а файлов правки у шага кода не было.
import ast, os, sys

out = []
ROOTS = ("echo_sync", "scripts", "tools", "nodes", "artifacts", "cloud_context")


def strs(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return [n.value]
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
        return strs(n.left) + strs(n.right)
    return []


for t in sys.argv[1:]:
    try:
        tree = ast.parse(open(t, encoding="utf8").read())
    except Exception:
        continue
    for n in ast.walk(tree):
        rel = isinstance(n, ast.ImportFrom) and n.module and not n.level
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else ([n.module] if rel else [])
        subs = [n.module + "." + a.name for a in n.names] if rel else []
        for m in mods + subs:
            if m.split(".")[0] != "echo_sync":
                continue
            p = m.replace(".", "/")
            if os.path.isfile(p + ".py"):
                f = p + ".py"
            elif os.path.isfile(p + "/__init__.py"):
                f = p + "/__init__.py"
            elif os.path.isdir(os.path.dirname(p)) and not os.path.isdir(p) and (m in mods or m.split(".")[-1].islower()):
                f = p + ".py"
            else:
                continue
            if f not in out:
                out.append(f)
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            parts = strs(n)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and "/" in n.value:
            parts = [n.value]
        else:
            continue
        p = "/".join(s.strip("/") for s in parts if s)
        if not p or " " in p or ".." in p or p.split("/")[0] not in ROOTS or p.endswith("/"):
            continue
        if (os.path.isfile(p) or os.path.isdir(os.path.dirname(p))) and not os.path.isdir(p) and p not in out:
            out.append(p)
print(chr(10).join(out))
