#!/usr/bin/env python
"""Вердикт Р3/Р6. verdict.py --junit-dir D --base red_base/<parent12>.json --collected N --pytest-started FILE
Коды: 0 зелёный, 1 красный, 3 сбой инфраструктуры (повтор, не красный). Пишет verdict.json (--out)."""
import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junitlib  # noqa: E402


def decide(cand, base, collected):
    """Чистая функция: -> (code, reason, details)."""
    flaky = set(base.get("flaky", []))
    bfailed = base.get("failed", {})
    new_red, changed_sig = [], []
    for nid, sig in sorted(cand["failed"].items()):
        if nid in flaky:
            continue
        b = bfailed.get(nid)
        if b is None:
            new_red.append(nid)
        elif b.get("exc") != sig["exc"] or not junitlib.same_place(b.get("where", ""), sig["where"]):
            changed_sig.append(nid)
    new_skip = sorted(set(cand["skipped"]) - set(base.get("skipped", [])))
    n = len(cand["tests"])
    short = n < collected
    reasons = []
    if new_red:
        reasons.append("новые красные: %d" % len(new_red))
    if changed_sig:
        reasons.append("красные с другой подписью: %d" % len(changed_sig))
    if new_skip:
        reasons.append("новые пропуски: %d" % len(new_skip))
    if short:
        reasons.append("собрано %d < N=%d" % (n, collected))
    det = {"new_red": sorted(new_red + changed_sig), "changed_signature": changed_sig, "new_skipped": new_skip,
           "ran": n, "collected_expected": collected, "failed": len(cand["failed"])}
    if reasons:
        return 1, "; ".join(reasons), det
    # база для SHA кандидата (поле sha ставит поезд); упавшие из flaky родителя остаются в flaky
    det["red_base_next"] = {
        "collected": n,
        "failed": {k: v for k, v in sorted(cand["failed"].items()) if k not in flaky},
        "flaky": sorted(flaky & set(cand["tests"])),
        "skipped": sorted(cand["skipped"]),
    }
    return 0, "зелёный: упавшие ⊆ базы с той же подписью, пропуски ⊆ базы, собрано %d >= %d" % (n, collected), det


def load_shards(d, k):
    """Таблица решения координатора 12. -> (cand, None) или (None, (code, reason))."""
    shards = sorted(x for x in (os.listdir(d) if os.path.isdir(d) else []) if os.path.isdir(os.path.join(d, x)))
    if len(shards) < k:
        return None, (3, "осколков %d из %d (Р6)" % (len(shards), k))
    infra, red, files = [], [], []
    for s in shards:
        sd = os.path.join(d, s)
        if not os.path.exists(os.path.join(sd, "pytest_started")):
            infra.append("%s: нет pytest_started" % s); continue
        try:
            code = int(open(os.path.join(sd, "pytest_exit"), encoding="utf-8").read().strip())
        except (OSError, ValueError):
            infra.append("%s: метка есть, нет pytest_exit (машину убили)" % s); continue
        if code in (2, 3, 4, 5):
            red.append("%s: pytest_exit=%d" % (s, code)); continue
        if code not in (0, 1):
            infra.append("%s: pytest_exit=%d вне 0–5" % (s, code)); continue
        x = os.path.join(sd, "junit.xml")
        try:
            ET.parse(x)
        except (OSError, ET.ParseError) as e:
            infra.append("%s: pytest_exit=%d, junit.xml нет/битый" % (s, code)); continue
        files.append(x)
    if infra:
        return None, (3, "; ".join(infra) + " (Р6)")
    if red:
        return None, (1, "pytest не дошёл до результата после старта: " + "; ".join(red))
    return junitlib.load_files(files), None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--junit-dir", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--collected", type=int, required=True)
    ap.add_argument("--pytest-started", help="устарело: метка одного прогона без осколков")
    ap.add_argument("--shards", type=int, help="число осколков K: раскладка D/<shard>/{junit.xml,pytest_started,pytest_exit}")
    ap.add_argument("--out", default="verdict.json")
    a = ap.parse_args(argv)

    def finish(code, reason, det=None):
        v = {"verdict": {0: "green", 1: "red", 3: "infra"}[code], "code": code, "reason": reason, "new_red": []}
        v.update(det or {})
        try:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(v, f, ensure_ascii=False, indent=1)
        except OSError as e:
            print("verdict.json не записан: %s" % e, file=sys.stderr)
        print("verdict=%s code=%d: %s" % (v["verdict"], code, reason))
        return code

    try:
        if a.shards is not None:
            cand, early = load_shards(a.junit_dir, a.shards)
            if early:
                return finish(*early)
        else:
            if not a.pytest_started or not os.path.exists(a.pytest_started):
                return finish(3, "нет метки «pytest стартовал»: сбой до запуска тестов (Р6)")
            try:
                cand = junitlib.load_dir(a.junit_dir)
            except FileNotFoundError:
                return finish(3, "нет junit в %s (Р6)" % a.junit_dir)
            except ET.ParseError as e:
                return finish(3, "битый junit: %s (Р6)" % e)
        try:
            with open(a.base, encoding="utf-8") as f:
                base = json.load(f)
        except (OSError, ValueError) as e:
            return finish(3, "нет или битая база красных %s: %s" % (a.base, e))
        code, reason, det = decide(cand, base, a.collected)
        return finish(code, reason, det)
    except Exception as e:  # любой внутренний сбой — не красный
        return finish(3, "внутренний сбой: %s: %s" % (type(e).__name__, e))


if __name__ == "__main__":
    sys.exit(main())
