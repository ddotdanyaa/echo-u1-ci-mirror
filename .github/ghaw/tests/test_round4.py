"""Круг 4 приёмки станка (09.12): три группы потерь круга 3 (1/14 слит), по артефактам прогонов на main 6c6b94d3. Без сети, без ключей.

(в) U159.v9: зелёная правка (final:ready) конфликтует со свежей claude/one -> infra:stale_base, PR нет, карточка идёт с нуля.
    Теперь: ветка перекладывается с -X theirs, и если тест карточки на новой базе зелёный - PR уходит (пачку Trunk всё равно проверит);
    красный - прежний возврат stale_base, ветка карточки не тронута.
(б) E7-36.v8 (222) и U94.6.v9 (2856): после «новых красных» повтор шёл ПОСЛЕДОВАТЕЛЬНО (300 с, на 222 теста 126 с, на 2856 - обрыв, rc=4 «без итога» -> всё красное);
    mini получал все 2856 id в задании (LimitsExceeded) и стартовал от базы, а не от дерева coder (код продукта откатывал mswea_gate).
(а) U129.v9: на базе «1 passed, 1 error» (RuntimeError в teardown фикстуры) - тест красный не по assert, правкой кода не лечится.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

GHAW = pathlib.Path(__file__).resolve().parents[1]
_GB = r"C:\Program Files\Git\bin\bash.exe"
BASH = _GB if os.path.exists(_GB) else shutil.which("bash")   # на ноутбуке shutil.which находит WSL bash без дистрибутива
CA = (GHAW / "card_attempt.sh").read_text(encoding="utf-8")
FT = (GHAW / "fast_tests.sh").read_text(encoding="utf-8")
MS = (GHAW / "mswea_step.sh").read_text(encoding="utf-8")


def fn(src, name):
    m = re.search(r"^%s\(\) \{[^\n]*\}$|^%s\(\) \{(?:(?!^\}).)*^\}" % (name, name), src, re.M | re.S)
    assert m, f"нет функции {name}"
    return m.group(0)


def bash(tmp, script, *args, cwd=None):
    b = tmp / "bin"; b.mkdir(exist_ok=True)
    exe = pathlib.Path(sys.executable).as_posix()
    (b / "python").write_text('#!/bin/sh\nexec "%s" "$@"\n' % exe, encoding="utf-8")
    # python.exe на Windows печатает CRLF; в CI (Linux) tr ничего не меняет
    (b / "python3").write_text('#!/bin/sh\n"%s" "$@" | tr -d "\\r"\n' % exe, encoding="utf-8")
    for n in ("python", "python3"):
        (b / n).chmod(0o755)
    env = dict(os.environ, PATH=b.as_posix() + os.pathsep + os.environ["PATH"], PYTHONUTF8="1")
    return subprocess.run([BASH, "-c", script, "x", *args], capture_output=True, text=True, env=env, encoding="utf-8", cwd=cwd)


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


# ---------- (в) stale_base ----------
def _conflict_repo(tmp):
    o, w = tmp / "o.git", tmp / "w"
    git(tmp, "init", "-q", "--bare", "-b", "claude/one", str(o)); git(tmp, "clone", "-q", str(o), str(w))
    (w / "a.txt").write_text("l1\nbase\nl3\n"); git(w, "add", "."); git(w, "commit", "-qm", "base"); git(w, "push", "-q", "origin", "HEAD:claude/one")
    git(w, "checkout", "-q", "-b", "ghaw/x"); (w / "a.txt").write_text("l1\ncard\nl3\n"); git(w, "commit", "-qam", "card")
    other = tmp / "w2"; git(tmp, "clone", "-q", str(o), str(other))
    (other / "a.txt").write_text("l1\nupstream\nl3\n"); git(other, "commit", "-qam", "up"); git(other, "push", "-q", "origin", "HEAD:claude/one")
    res = tmp / "res"; res.mkdir(); (res / "branch").write_text("ghaw/x\n"); (res / "files").write_text("a.txt\n")
    return w, res


def _fresh(tmp, w, res, green):
    s = 'GIT_ID=(-c user.name=t -c user.email=t@t)\nstale_card_green() { return %d; }\n' % (0 if green else 1) + fn(CA, "fresh_base") + '\nfresh_base "$1"; echo rc=$?'
    r = bash(tmp, s, str(res).replace("\\", "/"), cwd=w)
    return r.stdout.strip().splitlines()[-1], r.stdout + r.stderr


def test_conflicting_green_branch_is_rebased_when_card_test_stays_green(tmp_path):
    w, res = _conflict_repo(tmp_path)
    rc, out = _fresh(tmp_path, w, res, True)
    assert rc == "rc=0", out
    git(w, "merge-base", "--is-ancestor", "FETCH_HEAD", "ghaw/x")
    assert (res / "files").read_text().split() == ["a.txt"]


def test_conflicting_branch_stays_untouched_when_card_test_goes_red(tmp_path):
    w, res = _conflict_repo(tmp_path)
    before = git(w, "rev-parse", "ghaw/x").strip()
    rc, out = _fresh(tmp_path, w, res, False)
    assert rc == "rc=3", out
    assert git(w, "rev-parse", "ghaw/x").strip() == before


# ---------- (б) повтор новых красных и ступень mini ----------
def test_repeat_of_new_reds_runs_parallel_and_survives_usage_error(tmp_path):
    fake = tmp_path / "fakepytest.sh"
    fake.write_text('#!/bin/sh\nprintf "%s " "$@" >> "$ARGLOG"; echo >> "$ARGLOG"\nfor a in "$@"; do case "$a" in @*) echo "ERROR: not found"; exit 4;; esac; done\n'
                    'echo "FAILED tests/a.py::t1 - x"; echo "1 failed in 1s"; exit 1\n', encoding="utf-8"); fake.chmod(0o755)
    W = tmp_path / "W"; W.mkdir(); (W / "new.ids").write_bytes(b"tests/a.py::t1\ntests/a.py::t2\n")
    log = tmp_path / "args.log"
    s = f'W={W.as_posix()}\nPYT=({fake.as_posix()})\nexport ARGLOG={log.as_posix()}\n' + fn(FT, "ids_of") + "\n" + fn(FT, "repeat_new") + '\nrepeat_new; echo rc=$?; cat "$W/new.ids"'
    r = bash(tmp_path, s)
    assert r.stdout.split() == ["rc=0", "tests/a.py::t1"], r.stdout + r.stderr
    first = log.read_text().splitlines()[0]
    assert "-n auto" in first, first


def test_mini_gets_capped_id_list(tmp_path):
    f = tmp_path / "broken.ids"; f.write_text("".join(f"tests/t.py::t{i}\n" for i in range(2856)))
    r = bash(tmp_path, fn(MS, "mswea_cap_ids") + '\nmswea_cap_ids "$1"; wc -l < "$1"', f.as_posix())
    assert r.stdout.split() == ["2856", "30"] or r.stdout.split()[-1] == "30", r.stdout + r.stderr


def _gate_repo(tmp):
    w = tmp / "g"; (w / "echo_sync").mkdir(parents=True); (w / "tests").mkdir()
    (w / "echo_sync" / "m.py").write_text("V = 1\n"); (w / "tests" / "test_m.py").write_text("from echo_sync import m\n\ndef test_v():\n    assert m.V == 1\n\ndef test_other():\n    assert m.V == 2\n")
    (w / "echo_sync" / "__init__.py").write_text("")
    git(w, "init", "-q"); git(w, "add", "."); git(w, "commit", "-qm", "base")
    (w / "echo_sync" / "m.py").write_text("V = 2\n")   # правка coder
    (tmp / "W").mkdir(); (tmp / "W" / "aider_all.log").write_text("Tokens: 1\n")
    return w


def _gate(tmp, keep):
    w = _gate_repo(tmp)
    s = f'W={(tmp / "W").as_posix()}\nTF=(tests/test_m.py)\n' + (f"MSWEA_KEEP_TREE=1\n" if keep else "") + fn(MS, "mswea_gate") + '\nmswea_gate; echo rc=$?; cat echo_sync/m.py'
    r = bash(tmp, s, cwd=w)
    return r.stdout.split(), r.stdout + r.stderr


def test_after_gates_stage_keeps_coder_tree(tmp_path):
    out, full = _gate(tmp_path, True)
    assert out[0] == "rc=0" and out[-1] == "2", full


def test_plain_stage_still_starts_from_base(tmp_path):
    out, full = _gate(tmp_path, False)
    assert out[-1] == "1", full


# ---------- (а) негодный тест: красный на базе не по assert ----------
def test_teardown_error_with_passed_body_is_bad_test(tmp_path):
    f = tmp_path / "base.txt"
    f.write_text("____ ERROR at teardown of test_U129 ____\nRuntimeError: Event loop is closed\nERROR tests/verify/misc/test_v_U129.py::test_U129 - RuntimeError\n1 passed, 1 error in 2.73s\n")
    r = bash(tmp_path, fn(CA, "bad_test_base") + '\nbad_test_base "$1"; echo rc=$?', f.as_posix())
    assert r.stdout.split()[-1] == "rc=0", r.stdout + r.stderr


def test_assert_failure_is_not_bad_test(tmp_path):
    f = tmp_path / "base.txt"
    f.write_text("E  AssertionError: x\nFAILED tests/verify/a/test_v_X.py::t - AssertionError: x\n1 failed in 3.3s\n")
    r = bash(tmp_path, fn(CA, "bad_test_base") + '\nbad_test_base "$1"; echo rc=$?', f.as_posix())
    assert r.stdout.split()[-1] == "rc=1", r.stdout + r.stderr
