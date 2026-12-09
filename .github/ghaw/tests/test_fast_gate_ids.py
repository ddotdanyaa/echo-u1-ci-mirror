"""fac-199 (09.12): быстрые соседи правки - только настоящие id тестов, и без файлов с отдельными машинами Trunk.

Замер: 19 прогонов GHAW Echo Worker на main 93614565, 13 событий card:breaks_fast_tests (журналы агента, по строкам [cN]):
 - 7 из 13 в списке «новых красных» стояли tests/test_g3_matrix.py::test_holdout[...]: файл идёт в Trunk отдельной машиной и исключён
   из быстрого набора через --ignore, но список соседей (aff.lst) передаёт файлы тестов аргументами, а явный аргумент pytest --ignore
   обходит (initpath). На базе (--lf по каталогу tests) файл исключён и не прогнан - тест «зелёный на базе» => «новый красный»;
   повтор новых красных без -n шёл 300 с, timeout стирал итог (rc=124) - всё считалось красным;
 - 3 из 13 в списке стояли строки журнала «ERROR    asyncio:base_events.py:1833 Task exception was never retrieved» (3680 «id» у U94.6):
   ids_of брал любую строку «ERROR <что угодно>»; mini получал их как имена тестов, pytest rc=4, sig=mswea_skip:test_not_runnable.
fac-185 закрыл тот же класс в card_attempt.sh и mswea_step.sh, но не в ids_of - замок усилен там, где id рождаются. Без сети, без ключей.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

GHAW = pathlib.Path(__file__).resolve().parents[1]
BASH = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"
SCRIPT = (GHAW / "fast_tests.sh").read_text(encoding="utf-8")

PYTEST_TAIL = """\
------------------------------ Captured log call -------------------------------
ERROR    asyncio:base_events.py:1833 Task exception was never retrieved
ERROR    echo-sync:helper_bridge.py:88 echo-sync helper write failure reason=helper_queue_full
=========================== short test summary info ============================
FAILED tests/test_a.py::test_one - AssertionError: x
FAILED tests/test_a.py::test_param[a b] - assert 1 == 2
ERROR tests/verify/kind_a/test_v_U31.py - ModuleNotFoundError: No module named 'x'
ERROR tests/test_c24_ext_why.py
ERROR tests/test_b.py::test_setup_fails
2 failed, 3 error
"""


def _fn(name):
    m = re.search(r"(?ms)^%s\(\) \{.*?^\}" % name, SCRIPT)
    assert m, f"в fast_tests.sh нет функции {name}"
    return m.group(0)


def _bash(tmp_path, script, *args):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    shim = bindir / "python3"
    shim.write_text('#!/bin/sh\nexec "%s" "$@"\n' % pathlib.Path(sys.executable).as_posix(), encoding="utf-8")
    shim.chmod(0o755)
    env = dict(os.environ, PATH=bindir.as_posix() + os.pathsep + os.environ["PATH"], PYTHONUTF8="1")
    r = subprocess.run([BASH, "-c", script, "x", *args], capture_output=True, text=True, env=env, encoding="utf-8")
    return r.stdout, r.stderr


def test_ids_of_takes_only_test_ids_not_log_lines(tmp_path):
    f = tmp_path / "out.txt"
    f.write_text(PYTEST_TAIL, encoding="utf-8")
    out, err = _bash(tmp_path, _fn("ids_of") + '\nids_of "$1"', f.as_posix())
    assert sorted(out.split("\n")[:-1]) == sorted([
        "tests/test_a.py::test_one",
        "tests/test_a.py::test_param[a b]",
        "tests/verify/kind_a/test_v_U31.py",
        "tests/test_c24_ext_why.py",
        "tests/test_b.py::test_setup_fails",
    ]), out + err


def test_own_machine_files_are_dropped_from_the_neighbours_list(tmp_path):
    lst = tmp_path / "aff.lst"
    lst.write_text("tests/test_a.py\ntests/test_g3_matrix.py\ntests/test_roads_lock.py\ntests/test_g3_matrix_extra.py\n", encoding="utf-8")
    out, err = _bash(tmp_path, _fn("drop_own_machines") + "\n" + "\n".join(
        l for l in SCRIPT.splitlines() if l.startswith("OWN_MACHINE_TESTS=")) + '\ndrop_own_machines "$1"; cat "$1"', lst.as_posix())
    assert out.split() == ["tests/test_a.py", "tests/test_g3_matrix_extra.py"], out + err


def test_one_list_feeds_both_the_ignore_args_and_the_neighbours_filter():
    # одно место: правка списка машин Trunk не расходится между --ignore и фильтром соседей
    assert len(re.findall(r"^OWN_MACHINE_TESTS=\(", SCRIPT, re.M)) == 1
    assert "--ignore=tests/test_g3_matrix.py" not in SCRIPT, "--ignore берётся из OWN_MACHINE_TESTS"
    assert "drop_own_machines" in _fn("fast_check")
