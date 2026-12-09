# Модули echo_sync, которые импортирует тест карточки, -> файлы правки для шага кода исполнителя (ghaw-echo-worker.md).
# Есть файл модуля - он; есть пакет - его __init__.py; нет файла, но есть папка-родитель - путь нового модуля (Aider создаст).
# Плюс пути файлов строкой в тесте ("scripts/x.txt" или ROOT / "scripts" / "x.txt") в папках правки: 06.12 карточка H31-11.1.1
# проверяла scripts/known_red.txt, а файлов правки у шага кода не было.
# Плюс импорты echo_sync помощников теста (06.12 12:40 ROW-E36.v1: охранный тест verify ходит в продукт через кит семьи
# question_kit.py, своих импортов echo_sync у теста нет - файлов правки не было, модель правила кит): модуль-помощник рядом
# с тестом или в tests/, имя не test_* и не conftest, один уровень.
import ast, os, sys

out = []
ROOTS = ("echo_sync", "scripts", "tools", "nodes", "artifacts", "cloud_context")


def strs(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return [n.value]
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
        return strs(n.left) + strs(n.right)
    return []


def parse(t):
    try:
        return ast.parse(open(t, encoding="utf8").read())
    except Exception:
        return None


def modules(tree):
    for n in ast.walk(tree):
        rel = isinstance(n, ast.ImportFrom) and n.module and not n.level
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else ([n.module] if rel else [])
        subs = [n.module + "." + a.name for a in n.names] if rel else []
        yield mods, subs


def echo_files(tree):
    for mods, subs in modules(tree):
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


def string_paths(tree):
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


def helpers(t, tree):
    d, res = os.path.dirname(t), []
    for mods, _ in modules(tree):
        for m in mods:
            top = m.split(".")[0]
            if top == "echo_sync" or top == "conftest":
                continue
            for c in (os.path.join(d, top + ".py"), os.path.join("tests", top + ".py")):
                if os.path.isfile(c):
                    c = c.replace(os.sep, "/")
                    if c not in res:
                        res.append(c)
                    break
    return res


later = []
for t in sys.argv[1:]:
    tree = parse(t)
    if tree is None:
        continue
    echo_files(tree)
    string_paths(tree)
    later += [h for h in helpers(t, tree) if h not in later and h not in sys.argv[1:]]
# fac-200: помощники помощников - ещё один уровень, включая test_*.py, которые кит берёт как общую фикстуру (kind_a_kit -> test_h3_tempo: call
# поднимает ControlledMedia; прямого импорта продукта у кита нет). Замер 09.12: 25 из 39 несовпадений SEARCH Aider - в controlled_media.py вне чата
for h in list(later):
    tree = parse(h)
    if tree is not None:
        later += [x for x in helpers(h, tree) if x not in later and x not in sys.argv[1:]]
for h in later:
    tree = parse(h)
    if tree is not None:
        echo_files(tree)
print(chr(10).join(out))
