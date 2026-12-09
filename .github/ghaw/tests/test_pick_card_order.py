"""fac-204 (09.12): класс, названный в тексте теста, не двигает фасад в чате Aider выше файлов карточки.

Замер 09.12 на дереве claude/one (17 влитых ROW-PR, есть изменённые файлы echo_sync/ и тест): в чат попадало 8 из 26 реально изменённых файлов,
в 8 из 17 выбор превышал бюджет 90 КБ; в красных карточках волн (U134, U141, U94, U94.3, U94.8, U64) в чате один controlled_media.py на 170856 байт,
а движок лежит в cm_base/cm_answer/portioner. Причина - вес +3 за класс из текста теста (fac-200 C1): охранные тесты пишут «through the real ControlledMedia»
почти всегда, и фасад побеждал. Счёт по именам (`used`) нигде не заполнялся, +3 был единственным признаком. Теперь: продукт раньше tests/, порядок карточки.
Без сети, без ключей.
"""
import os
import pathlib
import shutil
import subprocess
import sys

from test_aider_files import _fn, _imports, _tree

BASH = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"


def _pick(tmp_path, card_files, bud=90000, first=None):
    cand = _imports(tmp_path)
    if first:   # порядок кандидатов в реальных красных карточках: фасад первым
        cand = [first] + [c for c in cand if c != first]
    script = _fn("code_rank") + "\n" + _fn("pick_code_files") + '\nTF=(tests/verify/k/test_v_X.py); CODE=(%s); TIMP=("$@"); pick_code_files %d; printf "%%s\n" "${CODE[@]}"' % (" ".join(card_files), bud)
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    (bindir / "python3").write_text('#!/bin/sh\nexec "%s" "$@"\n' % pathlib.Path(sys.executable).as_posix(), encoding="utf-8")
    r = subprocess.run([BASH, "-c", script, "x", *cand], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8",
                       env=dict(os.environ, PATH=bindir.as_posix() + os.pathsep + os.environ["PATH"], PYTHONUTF8="1"))
    assert r.stdout.split(), r.stderr
    return r.stdout.split()


def test_class_named_in_the_test_text_does_not_push_a_facade_over_the_card_files(tmp_path):
    _tree(tmp_path)   # в тексте теста: «through the real ControlledMedia»; controlled_media.py определяет этот класс
    (tmp_path / "echo_sync" / "portioner.py").write_text("def advance(p):\n    return p\n" + "# pad\n" * 9000, encoding="utf-8")
    picked = _pick(tmp_path, ["echo_sync/portioner.py"])
    assert picked[0] == "echo_sync/portioner.py", picked   # файл из карточки идёт первым, не фасад из текста теста


def test_the_facade_bigger_than_the_budget_does_not_take_the_whole_context(tmp_path):
    _tree(tmp_path)
    (tmp_path / "echo_sync" / "controlled_media.py").write_text("class ControlledMedia:\n    pass\n" + "# pad\n" * 28500, encoding="utf-8")   # ~170 КБ как в дереве
    (tmp_path / "echo_sync" / "portioner.py").write_text("def advance(p):\n    return p\n" + "# pad\n" * 9000, encoding="utf-8")
    picked = _pick(tmp_path, ["echo_sync/portioner.py"])
    total = sum((tmp_path / p).stat().st_size for p in picked)
    assert "echo_sync/controlled_media.py" not in picked and total <= 90000, (picked, total)


def test_a_facade_bigger_than_the_budget_is_not_first_when_only_test_imports_are_left(tmp_path):
    _tree(tmp_path)   # карточка файлов не назвала: кандидаты только из импортов теста, controlled_media.py первый в их порядке
    (tmp_path / "echo_sync" / "controlled_media.py").write_text("class ControlledMedia:\n    pass\n" + "# pad\n" * 28500, encoding="utf-8")
    picked = _pick(tmp_path, [], first="echo_sync/controlled_media.py")
    total = sum((tmp_path / p).stat().st_size for p in picked)
    assert "echo_sync/controlled_media.py" not in picked and total <= 90000, (picked, total)


def test_a_card_file_bigger_than_the_budget_still_goes_first(tmp_path):
    _tree(tmp_path)
    (tmp_path / "echo_sync" / "cm_kind.py").write_text("def kind(t):\n    return t\n" + "# pad\n" * 40000, encoding="utf-8")   # карточка прямо называет его: он правится
    picked = _pick(tmp_path, ["echo_sync/cm_kind.py"])
    assert picked[0] == "echo_sync/cm_kind.py", picked


def test_aider_step_has_no_raw_cr_or_lf_inside_tr_quotes():
    # fac-204: сырой CR в кавычках tr читает Python (текстовый режим) как LF и склеивает пути; нужна запись из двух символов: обратная косая и r
    raw = open(os.path.join(os.path.dirname(__file__), "..", "aider_step.sh"), "rb").read()
    assert b"\r" not in raw
    assert b"tr -d '" + bytes([92, 114]) + b"')" in raw
