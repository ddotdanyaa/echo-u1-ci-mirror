"""fac-200 (09.12): в чат Aider попадает модуль, который реально правится, а не первые попавшиеся по прямым импортам теста.

Замер журналов 19 прогонов на main 93614565: из 39 сбоев «SEARCH block failed to match» 25 - в echo_sync/controlled_media.py (170 КБ),
которого в чате не было (модель правила вслепую по карте репозитория на 2048 токенов); в чат шли echo_sync/__init__.py (39 раз),
settings.py (30), diagnostics.py (18). Причины, обе в выборе файлов:
 1) test_imports.py не шёл дальше первого уровня помощников и пропускал помощников с именем test_*: кит kind_a_kit берёт фикстуру call из
    test_h3_tempo, которая поднимает ControlledMedia, прямого импорта продукта у кита нет;
 2) импорты теста добавлялись в чат по порядку открытия, пока хватало бюджета 90 КБ, без ранжирования: большой файл, который правится,
    не помещался, мелкие помощники занимали бюджет. Теперь один отбор code_rank (имена, которые зовёт тест и его помощники) по всем кандидатам.
Без сети, без ключей.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

GHAW = pathlib.Path(__file__).resolve().parents[1]
BASH = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"
STEP = (GHAW / "aider_step.sh").read_text(encoding="utf-8")


def _tree(root):
    def w(p, t):
        f = root / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(t, encoding="utf-8")
    w("echo_sync/__init__.py", "")
    w("echo_sync/settings.py", "DEFAULTS = {}\n" + "# pad\n" * 4000)
    w("echo_sync/textutil.py", "def normalize(t):\n    return t\n" + "# pad\n" * 6000)
    w("echo_sync/controlled_media.py", "class ControlledMedia:\n    def decide(self, text):\n        return 0\n" + "# pad\n" * 12000)
    w("tests/test_h3_tempo.py", "import pytest\nfrom echo_sync.controlled_media import ControlledMedia\n\n@pytest.fixture\ndef call():\n    return ControlledMedia()\n\nTICK = 1\n")
    w("tests/verify/k/kit.py", "from echo_sync.textutil import normalize\nfrom test_h3_tempo import TICK\n")
    src = '"""The words through the real ControlledMedia."""\nfrom kit import TICK\nfrom test_h3_tempo import call  # noqa\nfrom echo_sync.settings import DEFAULTS\n\ndef test_x(call):\n    assert call.decide("a") == 1, DEFAULTS\n'
    w("tests/verify/k/test_v_X.py", src)


def _imports(root):
    r = subprocess.run([sys.executable, "-I", str(GHAW / "test_imports.py"), "tests/verify/k/test_v_X.py"], cwd=root, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return [l.strip() for l in r.stdout.splitlines() if l.strip()]


def test_fixture_helper_named_test_reaches_the_product_module_it_drives(tmp_path):
    _tree(tmp_path)
    got = _imports(tmp_path)
    assert "echo_sync/controlled_media.py" in got, got   # через kit -> test_h3_tempo (call)
    assert "echo_sync/textutil.py" in got and "echo_sync/settings.py" in got


def _fn(name):
    m = re.search(r"(?ms)^%s\(\) \{.*?^\}" % name, STEP)
    assert m, f"в aider_step.sh нет функции {name}"
    return m.group(0)


def test_pick_ranks_all_candidates_and_keeps_the_edited_big_file(tmp_path):
    _tree(tmp_path)
    cand = _imports(tmp_path)
    rank = _fn("code_rank")
    script = rank + "\n" + _fn("pick_code_files") + '\nTF=(tests/verify/k/test_v_X.py); CODE=(); TIMP=("$@"); pick_code_files 90000; printf "%s\\n" "${CODE[@]}"'
    bindir = tmp_path / "bin"
    bindir.mkdir()
    shim = '#!/bin/sh\nexec "%s" "$@"\n' % pathlib.Path(sys.executable).as_posix()
    (bindir / "python3").write_text(shim, encoding="utf-8")
    r = subprocess.run([BASH, "-c", script, "x", *cand], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8",
                       env=dict(os.environ, PATH=bindir.as_posix() + os.pathsep + os.environ["PATH"], PYTHONUTF8="1"))
    picked = r.stdout.split()
    assert picked, r.stderr
    assert "echo_sync/controlled_media.py" in picked, (picked, r.stderr)   # его зовёт фикстура call теста - правится он, хоть и больше бюджета
    total = sum((tmp_path / p).stat().st_size for p in picked)
    assert total <= 90000 or len(picked) == 1, (picked, total)


def test_code_step_uses_one_pick_not_the_order_of_opening():
    body = _fn("code_step")
    assert "pick_code_files" in body
    assert "вне бюджета контекста: $f" not in body, "прежний отбор импортов теста по порядку открытия убран"
