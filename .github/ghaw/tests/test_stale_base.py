"""G7/G8 (09.12): зелёный результат карточки не теряется на сдвиге базы; карточки одного файла идут по очереди; контракт ставит litellm.

Замер: прогон 48296237864 (U253.v2) - safe_outputs «failed to rebase commit range onto current GraphQL parent», конфликт echo_sync/cm_kind.py
после слияния PR 953 и 955; карточка вернулась только через reconciler и повторный прогон с нуля. Без сети, без ключей.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

GHAW = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GHAW))
import batch_cards as bc  # noqa: E402

BASH = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"
SCRIPT = (GHAW / "card_attempt.sh").read_text(encoding="utf-8")


def _fn(name):
    m = re.search(r"(?ms)^%s\(\) \{.*?^\}" % name, SCRIPT)
    assert m, f"в card_attempt.sh нет функции {name}"
    return m.group(0)


def _git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


def _repo(tmp_path, upstream_file, upstream_text):
    """origin (claude/one) + клон; ветка ghaw/x с правкой a.txt; потом origin уходит вперёд."""
    o, w = tmp_path / "o.git", tmp_path / "w"
    _git(tmp_path, "init", "-q", "--bare", "-b", "claude/one", str(o))
    _git(tmp_path, "clone", "-q", str(o), str(w))
    (w / "a.txt").write_text("base\n"); (w / "b.txt").write_text("base\n")
    _git(w, "add", "."); _git(w, "commit", "-qm", "base"); _git(w, "push", "-q", "origin", "HEAD:claude/one")
    _git(w, "checkout", "-q", "-b", "ghaw/x"); (w / "a.txt").write_text("card\n"); _git(w, "commit", "-qam", "card")
    _git(w, "checkout", "-q", "claude/one") if False else None
    other = tmp_path / "w2"
    _git(tmp_path, "clone", "-q", str(o), str(other))
    (other / upstream_file).write_text(upstream_text); _git(other, "commit", "-qam", "upstream"); _git(other, "push", "-q", "origin", "HEAD:claude/one")
    res = tmp_path / "res"; res.mkdir(); (res / "branch").write_text("ghaw/x\n"); (res / "files").write_text("a.txt\n")
    return w, res


def _run(w, res):
    script = 'GIT_ID=(-c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com)\n' + _fn("fresh_base") + '\nfresh_base "$1"; echo rc=$?'
    r = subprocess.run([BASH, "-c", script, "x", str(res).replace("\\", "/")], cwd=w, capture_output=True, text=True)
    return r.stdout.strip().splitlines()[-1], r.stdout + r.stderr


def test_branch_is_moved_onto_fresh_base_when_files_differ(tmp_path):
    w, res = _repo(tmp_path, "b.txt", "upstream\n")
    rc, out = _run(w, res)
    assert rc == "rc=0", out
    assert _git(w, "merge-base", "--is-ancestor", "FETCH_HEAD", "ghaw/x") == ""
    assert (res / "files").read_text().split() == ["a.txt"], "files - только правка карточки, не чужие слияния"


def test_conflict_is_reported_and_repo_left_clean(tmp_path):
    w, res = _repo(tmp_path, "a.txt", "upstream\n")
    before = _git(w, "rev-parse", "ghaw/x")
    rc, out = _run(w, res)
    assert rc == "rc=3", out
    assert _git(w, "rev-parse", "ghaw/x") == before and _git(w, "status", "--porcelain") == ""


def test_batch_results_turns_stale_card_into_pipe_failure_not_card_failure():
    body = _fn("batch_results")
    assert "fresh_base" in body and "infra:stale_base" in body


def _it(cid, text, pr=2):
    card = {"card_id": cid, "source_row": cid, "details": text}
    return {"id": cid, "pr": pr, "card": card, "deps": set(), "psize": 1500}


def test_same_file_cards_go_one_per_pass_and_wait_for_live_ones():
    a = _it("A", "правь echo_sync/cm_kind.py", 1)
    b = _it("B", "тоже echo_sync/cm_kind.py", 2)
    c = _it("C", "tools/x.py", 3)
    live = {"L": {"card_id": "L", "details": "echo_sync/other.py"}}
    go, held = bc.hold_same_file([a, b, c], live.values())
    assert [x["id"] for x in go] == ["A", "C"] and [x["id"] for x in held] == ["B"]
    go, held = bc.hold_same_file([a, c], [{"card_id": "L", "details": "echo_sync/cm_kind.py"}])
    assert [x["id"] for x in go] == ["C"] and [x["id"] for x in held] == ["A"]


def test_card_without_named_files_is_never_held():
    go, held = bc.hold_same_file([_it("A", "без файлов"), _it("B", "без файлов")], [])
    assert len(go) == 2 and not held


def test_submit_uses_the_hold():
    assert "hold_same_file" in (GHAW / "submit_nodes.py").read_text(encoding="utf-8")


def test_contract_installs_litellm_for_router_mock_tests():
    wf = (GHAW.parent / "workflows" / "factory-contract.yml").read_text(encoding="utf-8")
    pin = re.search(r"litellm\[proxy\]==([0-9.]+)", (GHAW.parent / "workflows" / "ghaw-echo-worker.md").read_text(encoding="utf-8")).group(1)
    assert "litellm==" + pin in wf, "версия litellm в контракте = версия в исполнителе"
