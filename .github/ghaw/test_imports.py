# Модули echo_sync, которые импортирует тест карточки, -> файлы правки для шага кода исполнителя (ghaw-echo-worker.md).
# Есть файл модуля - он; есть пакет - его __init__.py; нет файла, но есть папка-родитель - путь нового модуля (Aider создаст).
import ast, os, sys

out = []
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
print(chr(10).join(out))
