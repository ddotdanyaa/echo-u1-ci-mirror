#!/usr/bin/env python
"""Сырые junit калибровки -> red_base/<sha12>.json.
junit2base.py --sha SHA --junit-dir D1 [D2 ...] [--collected N] --out F
Красный во всех прогонах -> failed (подпись от первого прогона); в части -> flaky;
пропущенные — объединение; collected по умолчанию = max числа тестов в прогонах."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junitlib  # noqa: E402


def build(sha, runs, collected=None):
    all_failed = set().union(*[set(r["failed"]) for r in runs])
    failed, flaky = {}, []
    for nid in sorted(all_failed):
        if all(nid in r["failed"] for r in runs):
            failed[nid] = next(r["failed"][nid] for r in runs)
        else:
            flaky.append(nid)
    skipped = sorted(set().union(*[r["skipped"] for r in runs]) - all_failed)
    n = collected if collected is not None else max(len(r["tests"]) for r in runs)
    return {"sha": sha, "collected": n, "failed": failed, "flaky": flaky, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sha", required=True)
    ap.add_argument("--junit-dir", nargs="+", required=True, help="по папке на прогон")
    ap.add_argument("--collected", type=int)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        runs = [junitlib.load_dir(d) for d in a.junit_dir]
    except Exception as e:
        print("сбой: %s" % e, file=sys.stderr)
        return 3
    base = build(a.sha, runs, a.collected)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("red=%d flaky=%d skipped=%d collected=%d" % (len(base["failed"]), len(base["flaky"]), len(base["skipped"]), base["collected"]))
    for nid, s in sorted(base["failed"].items()):
        print("  %s | %s | %s" % (nid, s["exc"], s["where"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
