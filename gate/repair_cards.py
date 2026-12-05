"""Генератор карточек-починок: queue/rejected/<ID>.json (+ .patch) -> queue/cards/<ID>.r<N>.json.
Без модели: детерминированно. Правила (координатор 05.12):
 - берём только «красный: …» и «красный (единственная правка): …»; «ворота диффа: …» модель не чинит;
 - тесты с подписью Timeout не кладём (плавающие, ими занят поезд); если ничего не осталось — карточки нет;
 - «конфликт: …» (правка не сливается с текущей базой, fac-149): сделать заново, зелёными должны быть affected_tests карточки;
 - круг N = число прежних карточек этой правки + 1, 1..4; круги считаются по всей цепочке X -> X.r1 -> X.r1.r1 (не больше 4 всего);
   после 4-го — строка карантина queue/quarantine/<ID>.json;
 - одна и та же запись отказа (подпись = хэш текста отказа и патча) второй раз карточку не даёт.
Запуск: python repair_cards.py --root . [--skip E35_g,PRE_no_lead]
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

MAX_ROUND = 4
RED = re.compile(r"^красный(?: \(единственная правка\))?:\s*(.*)$", re.S)
TEST = re.compile(r"(\S+?::\S+|\S+\.py)(\s*\([^)]*\))?")


def failing_tests(rejected):
    m = RED.match(rejected.strip())
    if not m:
        return None
    out = []
    for t in TEST.finditer(m.group(1)):
        if re.search(r"timeout", t.group(0), re.I):
            continue
        out.append(t.group(1))
    tail = m.group(1)
    # токен «Timeout» сразу после теста без скобок: «test_x Timeout»
    out = [x for x in out if not re.search(re.escape(x) + r"\s+Timeout", tail, re.I)]
    return out


def rounds_of(root, rid):
    cards = sorted((root / "queue" / "cards").glob(f"{rid}.r*.json"))
    rs = []
    for c in cards:
        try:
            rs.append(json.loads(c.read_text(encoding="utf-8")))
        except ValueError:
            pass
    return rs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--skip", default="")
    a = ap.parse_args()
    root = Path(a.root)
    skip = {x.strip() for x in a.skip.split(",") if x.strip()}
    made, log = 0, []
    # ID, которые уже снова в очереди поезда или приняты: своих карточек-починок по ним не держим и новых не делаем
    live = {f.stem for f in (root / "queue" / "ready").glob("*.json")}
    for f in (root / "queue" / "accepted").glob("*/*.json"):
        if f.name != "accepted.json":
            live.add(f.stem)
    for cf in sorted((root / "queue" / "cards").glob("*.r*.json")):
        rid0 = cf.name.rsplit(".r", 1)[0]
        try:
            if json.loads(cf.read_text(encoding="utf-8")).get("origin") != "repair":
                continue
        except ValueError:
            continue
        if rid0 in live:
            cf.unlink(); log.append(f"{rid0}: карточка {cf.name} удалена — правка уже в ready/accepted")
    for jf in sorted((root / "queue" / "rejected").glob("*.json")):
        d = json.loads(jf.read_text(encoding="utf-8"))
        rid = d.get("id") or jf.stem
        rej = (d.get("rejected") or "").strip()
        pf = jf.with_suffix(".patch")
        why, conflict = None, False
        if rid in live: why = "правка уже в ready/accepted"
        elif rid in skip: why = "в списке пропуска (вернёт владелец поезда)"
        elif rej.startswith("ворота диффа"): why = "отказ ворот диффа: модель не чинит"
        elif not pf.exists(): why = "нет файла .patch"
        else:
            tests = failing_tests(rej)
            conflict = tests is None and rej.startswith("конфликт")
            if conflict: tests = list(d.get("affected_tests") or [])
            if tests is None: why = "неизвестный формат отказа"
            elif not tests: why = "конфликт, а тестов у карточки нет" if conflict else "остались только Timeout-тесты"
        if why:
            log.append(f"{rid}: пропуск — {why}"); continue
        sig = hashlib.sha1((rej + hashlib.sha1(pf.read_bytes().replace(bytes([13,10]), bytes([10]))).hexdigest()).encode("utf-8")).hexdigest()[:12]
        prev = rounds_of(root, rid)
        if any(c.get("rejected_sig") == sig for c in prev):
            log.append(f"{rid}: пропуск — карточка по этой записи отказа уже есть"); continue
        n = max([c.get("round", 0) for c in prev] + [0]) + 1
        # круги по всей цепочке: отказ карточки-починки X.r1 даёт X.r1.r1, а не круг 1 заново (правило владельца - не больше 4 кругов)
        depth = len(re.findall(r"\.r\d+", re.search(r"(?:\.r\d+)*$", rid).group(0)))
        if n > MAX_ROUND or depth + n > MAX_ROUND:
            q = root / "queue" / "quarantine"; q.mkdir(parents=True, exist_ok=True)
            qf = q / f"{rid}.json"
            if not qf.exists():
                qf.write_text(json.dumps({"id": rid, "reason": f"{MAX_ROUND} круга починки исчерпаны (правило владельца: не больше 4 кругов)",
                                          "last_rejected": rej, "patch": f"queue/rejected/{rid}.patch", "order": d.get("order")},
                                         ensure_ascii=False, indent=1), encoding="utf-8")
            log.append(f"{rid}: карантин после {MAX_ROUND} кругов"); continue
        aff = d.get("affected_tests") or []
        card = {
            "card_id": f"{rid}.r{n}",
            "source_row": rid,
            "title": f"Починить {rid} на текущей claude/one",
            "description": (f"Правка {rid} не сливается с текущей claude/one ({rej[:120]}). Перенести правку из патча на текущую claude/one, сохранив её смысл; тесты карточки зелёные."
                            if conflict else f"Правка {rid} отклонена поездом ({rej[:120]}). Исправить правку так, чтобы красные тесты стали зелёными и affected_tests остались зелёными."),
            "details": (f"Патч: queue/rejected/{rid}.patch. Источник: {d.get('source', '')}. Файлы: {', '.join(d.get('code_files') or [])}. "
                        + (f"Подозрение: {d.get('suspect_of')}. " if d.get("suspect_of") else "")
                        + (f"Примечание: {d['note']}" if d.get("note") else "")).strip(),
            "patch": f"queue/rejected/{rid}.patch",
            "testStrategy": ("Зелёные после переноса на текущую claude/one: " + " ".join(tests)) if conflict else ("Красные до правки, зелёные после: " + " ".join(tests)
                             + (". Плюс affected_tests исходной правки (остаются зелёными): " + " ".join(aff) if aff else "")),
            "priority": "high",
            "dependencies": [],
            "parent_task": None,
            "origin": "repair",
            "round": n,
            "target": d.get("target") or "claude/one",
            "order": d.get("order", 0),
            "rejected_sig": sig,
            "status": "ready",
        }
        cd = root / "queue" / "cards"; cd.mkdir(parents=True, exist_ok=True)
        (cd / f"{rid}.r{n}.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
        log.append(f"{rid}: карточка круга {n}"); made += 1
    print("\n".join(log)); print("карточек создано:", made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
