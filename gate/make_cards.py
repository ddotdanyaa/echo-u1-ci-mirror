"""П10б: tasks.json Task Master -> карточки очереди. Карточка без testStrategy НЕ выдаётся.

Вход:  --tasks tasks.json --row ROW-F01 --out DIR
Выход: DIR/cards/<row>.<id>.json (выданные), DIR/rejected/<row>.<id>.json (без теста, с причиной),
       DIR/summary.json; в stdout одна строка итога. Код 0 — есть хоть одна выданная карточка, 2 — ни одной.
Формат карточки — «предлагаю в контракт» (см. README.md).
"""
import argparse, json, re, sys
from pathlib import Path

MIN_TEST = 25  # символов: короче — это не тест, а отписка


def load_tasks(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    if isinstance(d, dict) and "tasks" in d:
        return d["tasks"]
    if isinstance(d, dict):  # тегированный формат {"master": {"tasks": [...]}}
        out = []
        for v in d.values():
            if isinstance(v, dict) and "tasks" in v:
                out.extend(v["tasks"])
        return out
    return []


def leaves(tasks):
    """Листья: подзадачи, если задачу раскрыли, иначе сама задача."""
    for t in tasks:
        subs = t.get("subtasks") or []
        if subs:
            for s in subs:
                yield f"{t['id']}.{s['id']}", s, t
        else:
            yield str(t["id"]), t, None


def has_test(x):
    """Проверяемый тест: путь к тесту (*.py, tests/, ::) и что красное до правки."""
    ts = x.get("testStrategy")
    if not (isinstance(ts, str) and len(ts.strip()) >= MIN_TEST):
        return False
    return bool(re.search(r"\.py|::|tests?/", ts)) and bool(re.search(r"красн|red|fail|падает|упад|до правки|before", ts, re.I))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--row", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--source-id", default="")      # ID строки бэклога ECHO (без ROW-)
    ap.add_argument("--priority", default="")       # P0..P3 строки
    ap.add_argument("--order", type=int, default=0)  # порядок строки (по приоритету)
    ap.add_argument("--target", default="")         # ветка, в которую пойдёт правка
    a = ap.parse_args()
    out = Path(a.out)
    (out / "cards").mkdir(parents=True, exist_ok=True)
    (out / "rejected").mkdir(parents=True, exist_ok=True)
    issued = rejected = 0
    for cid, leaf, parent in leaves(load_tasks(a.tasks)):
        safe = re.sub(r"[^\w.\-]", "_", f"{a.row}.{cid}")
        card = {
            "card_id": safe,
            "source_row": a.source_id or a.row,       # строка бэклога, из которой вышла карточка
            "row_priority": a.priority,
            "order": a.order,
            "title": leaf.get("title", ""),
            "description": leaf.get("description", ""),
            "details": leaf.get("details", "") or (parent or {}).get("details", ""),
            "testStrategy": (leaf.get("testStrategy") or "").strip(),
            "priority": leaf.get("priority") or (parent or {}).get("priority", "medium"),
            "dependencies": [str(d) for d in (leaf.get("dependencies") or [])],
            "parent_task": (parent or {}).get("title"),
            "origin": "task-master",
            **({"target": a.target} if a.target else {}),
            "status": "ready",
        }
        if re.match(r"\s*NOT_CODE\s*:", leaf.get("title", "")):
            card["status"] = "rejected"
            card["reason"] = "не код: " + re.sub(r"^\s*NOT_CODE\s*:\s*", "", leaf.get("title", ""))[:300]
            (out / "rejected" / f"{safe}.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
            rejected += 1
            continue
        if has_test(leaf):
            (out / "cards" / f"{safe}.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
            issued += 1
        else:
            card["status"] = "rejected"
            card["reason"] = "нет проверяемого testStrategy (нужны путь к тесту, что красное до правки, не короче %d символов)" % MIN_TEST
            (out / "rejected" / f"{safe}.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
            rejected += 1
    summ = {"row": a.row, "issued": issued, "rejected_no_test": rejected, "rejected": rejected}
    (out / "summary.json").write_text(json.dumps(summ, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False))
    return 0 if issued else 2


if __name__ == "__main__":
    sys.exit(main())
