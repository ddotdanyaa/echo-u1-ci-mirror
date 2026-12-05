"""Карточка P10 (JSON) -> текст задачи для Aider + meta.json (id, файлы кода, тесты). Только стандартная библиотека."""
import argparse, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument("--card", required=True); ap.add_argument("--tree", required=True)
ap.add_argument("--hint", default=""); ap.add_argument("--task", required=True); ap.add_argument("--meta", required=True)
a = ap.parse_args()
c = json.load(open(a.card, encoding="utf8"))
cid = re.sub(r"[^A-Za-z0-9._-]", "_", str(c.get("card_id") or c.get("id") or "card"))[:80]
text = "\n".join(str(c.get(k) or "") for k in ("title", "description", "details", "testStrategy"))
found = list(dict.fromkeys(re.findall(r"[\w./-]+\.py", text)))
code = c.get("code_files") or [p for p in found if not p.startswith("tests/") and os.path.isfile(os.path.join(a.tree, p))]
code = [p for p in code if os.path.isfile(os.path.join(a.tree, p))]
tests = c.get("affected_tests") or re.findall(r"tests/[\w./-]+\.py(?:::[\w\[\]\-.]+)?", text)
added = c.get("test_files_added") or []
tfiles = list(dict.fromkeys([t.split("::")[0] for t in tests] + added))
hint = open(a.hint, encoding="utf8", errors="replace").read()[:30000] if a.hint and os.path.exists(a.hint) else ""
msg = [f"Карточка {cid}: {c.get('title', '')}", "", str(c.get("description") or ""), "", str(c.get("details") or ""), "",
       "Проверка: " + str(c.get("testStrategy") or ""), "",
       "Правь только файлы кода из чата. Тесты не меняй и не создавай. Минимальная правка без лишнего.",
       "Если тесту нужна фикстура или имя, которых нет в дереве, добавь их: имена - в файл кода, фикстуры - в conftest.py рядом с тестом (новый файл создавай блоком SEARCH/REPLACE с пустым SEARCH).",
       "Ответ - только блоки SEARCH/REPLACE для файлов из чата. Не вызывай инструменты, не проси показать другие файлы, не пиши разметку вызовов: работай с тем, что в чате."]
if hint:
    msg += ["", "Подсказка: прежний патч для этой задачи на более старой базе (может не совпасть с текущим кодом; используй смысл, не копируй вслепую):", hint]
open(a.task, "w", encoding="utf8").write("\n".join(msg))
json.dump({"id": cid, "code_files": code, "tests": tests, "test_files": tfiles, "test_files_added": added,
           "has_hint": bool(hint)}, open(a.meta, "w", encoding="utf8"), ensure_ascii=False)
