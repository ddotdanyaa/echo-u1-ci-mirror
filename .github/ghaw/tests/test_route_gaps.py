"""fac-196: разрывы маршрута бэклог -> карточка -> подача -> раздача -> ступени 0/Aider/mini (задача 2 «Фабрика», 09.12). Без сети.

Каждый тест - разрыв, подтверждённый живым прогоном или журналом:
1. ROW-U249.v4 (прогон 48220749476, 09.12 03:28 UTC): готовый патч только с кодом, охранный тест лежит в verify factory-gates. Ступень 0b не
   накладывала verify, как ступень 1, и отказывала port:no_tests - машина занята ~8 минут, попытка списана. Теперь ступень 0b гонит тест из verify.
2. Подача отсеивала «карточка без теста» только у карточек без патча; карточка с патчем без тестов шла к машине.
3. Карточка починки охранного теста закрытой строки снималась как row_closed (ROW-U218.v5, флак test_v_U218 влит ручным PR 886).
4. autofeed режет текст строки на 1500 символах молча (37 из 120 открытых строк).
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

GH = pathlib.Path(__file__).resolve().parents[2]
CARD = (GH / "ghaw" / "card_attempt.sh").read_text(encoding="utf-8")
SUBMIT = (GH / "workflows" / "ghaw-submit-cards.yml").read_text(encoding="utf-8")
AUTOFEED = (GH / "workflows" / "autofeed.yml").read_text(encoding="utf-8")


def _bash():
    for p in (os.environ.get("GIT_BASH"), r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")):
        if p and os.path.exists(p):
            return p
    return None


def _func(text, name):
    m = re.search(r"^%s\(\) \{.*?^\}" % re.escape(name), text, re.M | re.S)
    assert m, name
    return m.group(0)


def _git(cwd, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True)


def _run_stage0b(tmp_path, patched_value, with_verify_test=True):
    """Рабочее дерево: база + коммит патча только с кодом; тест строки - только в verify ветки factory-gates (origin)."""
    bash = _bash()
    if not bash:
        pytest.skip("нет bash")
    fg = tmp_path / "fg"
    (fg / "verify/tests/verify/x").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "factory-gates", str(fg))
    if with_verify_test:
        (fg / "verify/tests/verify/x/test_v_X.py").write_text(
            "from echo_sync.mod import f\n\ndef test_x():\n    assert f() == 2\n", encoding="utf-8")
    else:
        (fg / "verify/README").write_text("пусто", encoding="utf-8")
    _git(fg, "add", "-A"); _git(fg, "commit", "-q", "-m", "fg")
    wt = tmp_path / "wt"; wt.mkdir()
    _git(wt, "init", "-q", "-b", "claude-one")
    (wt / "echo_sync").mkdir(); (wt / "echo_sync/__init__.py").write_text("", encoding="utf-8")
    (wt / "echo_sync/mod.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (wt / "tests").mkdir(); (wt / "tests/test_base.py").write_text("def test_b():\n    assert True\n", encoding="utf-8")
    _git(wt, "add", "-A"); _git(wt, "commit", "-q", "-m", "base")
    _git(wt, "remote", "add", "origin", fg.as_posix())
    (wt / "echo_sync/mod.py").write_text("def f():\n    return %d\n" % patched_value, encoding="utf-8")
    _git(wt, "commit", "-qam", "patch")
    w = tmp_path / "W"; w.mkdir()
    (w / "card.json").write_text(json.dumps({"card_id": "C1", "source_row": "X", "title": "t", "description": "d",
                                              "affected_tests": ["tests/verify/x/test_v_X.py"], "patch": "p"}), encoding="utf-8")
    (w / "hint.patch").write_text(subprocess.run(["git", "diff", "HEAD~1", "HEAD"], cwd=wt, capture_output=True, text=True,
                                                encoding="utf-8").stdout, encoding="utf-8")
    (w / "old_tests.lst").write_text("", encoding="utf-8")
    shutil.copy(GH / "ghaw" / "card2task.py", w / "card2task.py")
    bindir = tmp_path / "bin"; bindir.mkdir()
    (bindir / "python").write_text('#!/bin/sh\nexec "%s" "$@"\n' % pathlib.Path(sys.executable).as_posix(), encoding="utf-8")
    script = tmp_path / "run.sh"
    script.write_text("\n".join([
        "set +e",
        # ступень 0b зовёт pytest -n auto под flock; в пробе - тот же вызов без xdist и замка
        'pytest_lock() { local a=(); while [ $# -gt 0 ]; do if [ "$1" = -n ]; then shift 2; continue; fi; a+=("$1"); shift; done; "${a[@]}"; }',
        "flock() { shift; \"$@\"; }",
        _func(CARD, "stage0b_check"),
        'cd "%s"; W="%s"; GHAW_SLOT=t; PORT_MSG=' % (wt.as_posix(), w.as_posix()),
        'stage0b_check > "%s/out.txt" 2>&1; rc=$?; echo "rc=$rc msg=$PORT_MSG"' % tmp_path.as_posix()]), encoding="utf-8")
    env = dict(os.environ, PATH=bindir.as_posix() + os.pathsep + os.environ["PATH"], PYTHONUTF8="1", GIT_TERMINAL_PROMPT="0")
    r = subprocess.run([bash, script.as_posix()], capture_output=True, text=True, env=env, timeout=240, encoding="utf-8")
    out = (tmp_path / "out.txt").read_text(encoding="utf-8", errors="replace") if (tmp_path / "out.txt").exists() else ""
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "нет вывода: " + r.stderr[-500:], out


def test_stage0b_runs_verify_guard_test_for_code_only_patch(tmp_path):
    res, out = _run_stage0b(tmp_path, 2)
    assert res.startswith("rc=0 "), (res, out[-800:])


def test_stage0b_red_verify_test_goes_to_aider_patch_merge(tmp_path):
    res, out = _run_stage0b(tmp_path, 3)
    assert res.startswith("rc=10 "), (res, out[-800:])


def test_stage0b_no_test_anywhere_still_fails_before_model(tmp_path):
    res, out = _run_stage0b(tmp_path, 2, with_verify_test=False)
    assert res.startswith("rc=11 ") and "port:no_tests" in res, (res, out[-800:])


def test_submit_prefilter_covers_cards_with_patch():
    # проверка «у карточки есть тест и область правки» (card2task + test_imports.py) раньше шла только при пустом patch, область правки не проверялась
    block = SUBMIT[SUBMIT.index('if grep -qxF "$id" /tmp/subj.txt'):SUBMIT.index('if [ -n "$tri" ]')]
    assert "-z \"$(jq -r '.patch // empty' \"$f\")\"" not in block, "условие «без патча» осталось: карточка с патчем без тестов идёт к машине"
    fn = SUBMIT[SUBMIT.index("card_scope() {"):SUBMIT.index("echo no_scope; }")]
    assert '--hint "$hf"' in fn and "diff --git a/tests/" in fn and "test_imports.py" in fn, fn
    assert "queue/patches" in SUBMIT.split("- name: gh-aw")[0], "патчи карточек не в sparse-checkout подачи: проверка не увидит патч"


def test_submit_lets_repair_card_of_closed_row_through():
    cond = SUBMIT[SUBMIT.index('if grep -qxF "$id" /tmp/closed_cards.txt'):]
    cond = cond[:cond.index("\n")]
    assert "repair_closed" in cond, cond


def test_autofeed_marks_cut_row_text():
    assert "[:1500]" in AUTOFEED  # предел payload gh-aw 16384 байт: размер не растёт
    assert "текст строки обрезан" in AUTOFEED


def test_contract_runs_on_trunk_merge_branches_of_main_queue():
    import yaml
    wf = yaml.safe_load((GH / "workflows" / "factory-contract.yml").read_text(encoding="utf-8"))
    push = (wf.get("on") or wf.get(True))["push"]
    assert "trunk-merge/**" in push["branches"] and "main" in push["branches"], push
    assert "paths" not in push, "фильтр путей на push скрыл бы contract на пачке без .github"
    assert "contract" in wf["jobs"], "имя обязательной проверки очереди main - contract"
