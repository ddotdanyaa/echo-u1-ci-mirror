#!/usr/bin/env python
"""Последняя исправная версия станка (класс 6).

  lkg.py promote  --probe-cmd CMD | --workflow WF   [--remote origin] [--dry-run]
      проба station-next на toy/one; зелёная -> main перематывается вперёд, ветка station-lkg
      двигается (только ff); красная -> ничего не трогается (код 1).
  lkg.py rollback [--remote origin] [--dry-run]
      main = НОВЫЙ коммит с деревом вершины station-lkg station-lkg (без force, история цела).
Любая изменяющая команда git/gh при --dry-run печатается, а не выполняется.
"""
import argparse, subprocess, sys, time

TAG, NEXT, MAIN = "station-lkg", "station-next", "main"  # TAG — ветка, двигается только ff
LREF = f"refs/heads/{TAG}"


class Sh:
    def __init__(s, cwd, dry): s.cwd, s.dry = cwd, dry

    def read(s, *a):
        r = subprocess.run(a, cwd=s.cwd, capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout.strip(), r.stderr.strip()

    def do(s, *a):
        if s.dry:
            print("DRY-RUN:", " ".join(a)); return 0, "", ""
        r = s.read(*a)
        if r[0]: print(f"FAIL {' '.join(a)}: {r[2]}", file=sys.stderr)
        return r

    def rev(s, ref):
        c, o, _ = s.read("git", "rev-parse", "-q", "--verify", ref + "^{commit}")
        return o if c == 0 else None


def probe(sh, a):
    if a.probe_cmd:
        if sh.dry: print("DRY-RUN probe:", a.probe_cmd); return True
        return subprocess.run(a.probe_cmd, shell=True, cwd=sh.cwd).returncode == 0
    wf, t0 = a.workflow, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    sh.do("gh", "workflow", "run", wf, "--ref", NEXT, "-f", "target=toy/one")
    if sh.dry:
        print("DRY-RUN: gh run list/watch --exit-status (ждать результат пробы)"); return True
    sha = sh.rev(NEXT)
    for _ in range(30):  # найти запуск этой пробы по sha и времени
        time.sleep(5)
        c, o, _ = sh.read("gh", "run", "list", "--workflow", wf, "--branch", NEXT, "--limit", "5",
                          "--json", "databaseId,headSha,createdAt", "-q",
                          f'[.[]|select(.headSha=="{sha}" and .createdAt>="{t0}")][0].databaseId')
        if c == 0 and o.isdigit():
            return sh.read("gh", "run", "watch", o, "--exit-status")[0] == 0
    return False


def promote(sh, a):
    nxt = sh.rev(NEXT)
    if not nxt: print(f"нет ветки {NEXT}", file=sys.stderr); return 2
    main = sh.rev(MAIN)
    if main and sh.read("git", "merge-base", "--is-ancestor", main, nxt)[0] != 0:
        print(f"{MAIN} не предок {NEXT}: перемотка невозможна", file=sys.stderr); return 2
    if not probe(sh, a):
        print(f"проба красная: {MAIN} и {TAG} не тронуты"); return 1
    # перемотка main вперёд (только ff, без force)
    if sh.read("git", "symbolic-ref", "-q", "HEAD")[1] == f"refs/heads/{MAIN}":
        if sh.do("git", "merge", "--ff-only", nxt)[0]: return 2
    else:
        sh.do("git", "update-ref", f"refs/heads/{MAIN}", nxt, main or "")
    old = sh.rev(LREF)
    if old and sh.read("git", "merge-base", "--is-ancestor", old, nxt)[0] != 0:
        print(f"{TAG} не предок {NEXT}: не ff", file=sys.stderr); return 2
    sh.do("git", "update-ref", LREF, nxt, old or "")
    if a.remote:
        sh.do("git", "push", a.remote, f"{nxt}:refs/heads/{MAIN}")
        sh.do("git", "push", a.remote, f"{nxt}:{LREF}")  # обычный ff-push, без +
    print(f"{MAIN} и {TAG} -> {nxt[:12]}"); return 0


def rollback(sh, a):
    tag, main = sh.rev(LREF), sh.rev(MAIN)
    if not tag or not main: print("нет ветки station-lkg или main", file=sys.stderr); return 2
    c, ttree, _ = sh.read("git", "rev-parse", tag + "^{tree}")
    if ttree == sh.read("git", "rev-parse", main + "^{tree}")[1]:
        print("main уже совпадает с station-lkg"); return 0
    msg = f"rollback: дерево вершины {TAG} ({tag[:12]})"
    if sh.dry:
        print("DRY-RUN:", "git", "commit-tree", ttree, "-p", main, "-m", repr(msg)); new = "<new-commit>"
    else:
        c, new, e = sh.read("git", "commit-tree", ttree, "-p", main, "-m", msg)
        if c: print(e, file=sys.stderr); return 2
    if sh.read("git", "symbolic-ref", "-q", "HEAD")[1] == f"refs/heads/{MAIN}":
        sh.do("git", "read-tree", "-m", "-u", main + "^{tree}", ttree)  # рабочее дерево за main
    sh.do("git", "update-ref", f"refs/heads/{MAIN}", new, main)
    if a.remote: sh.do("git", "push", a.remote, f"{new}:refs/heads/{MAIN}")  # обычный ff-push
    print(f"{MAIN} -> {new[:12]} (новый коммит с деревом {TAG})"); return 0


def main(argv=None):
    p = argparse.ArgumentParser(); p.add_argument("cmd", choices=["promote", "rollback"])
    p.add_argument("--repo", default="."); p.add_argument("--remote")
    p.add_argument("--probe-cmd"); p.add_argument("--workflow"); p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv); sh = Sh(a.repo, a.dry_run)
    if a.cmd == "promote" and not (a.probe_cmd or a.workflow): p.error("нужен --probe-cmd или --workflow")
    return (promote if a.cmd == "promote" else rollback)(sh, a)


if __name__ == "__main__":
    sys.exit(main())
