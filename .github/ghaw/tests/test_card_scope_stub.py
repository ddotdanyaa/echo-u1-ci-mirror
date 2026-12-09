"""fac-201 (09.12): карточка с контрактом-заглушкой не идёт к машине - триаж stub_test (штатный card_scope в ghaw-submit-cards.yml).

Замер 19 прогонов на main 93614565: ROW-U157.v9 (tests/verify/route/test_v_U157.py) - единственный assert это
`assert False, "Test not yet implemented: ..."`; тест красный на любой базе, три ступени Aider/strong/mini ушли впустую.
Из 306 охранных тестов verify такой текст только у U157. Проверка статическая (без запуска тестов на машине подачи). Без сети.
"""
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[3]
YML = (ROOT / ".github/workflows/ghaw-submit-cards.yml").read_text(encoding="utf-8")
BASH = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"


def _fn(name):
    m = re.search(r"(?m)^\s*%s\(\) \{.*$" % name, YML)
    assert m, f"в ghaw-submit-cards.yml нет функции {name}"
    return m.group(0).strip()


def _run(tmp_path, rel, text, where):
    p = tmp_path / where / rel
    p.parent.mkdir(parents=True)
    p.write_text(text, encoding="utf-8")
    r = subprocess.run([BASH, "-c", _fn("stub_contract") + '\nstub_contract "$1"; echo rc=$?', "x", rel], cwd=tmp_path, capture_output=True, text=True)
    return r.stdout.strip().splitlines()[-1]


def test_stub_text_in_verify_is_found(tmp_path):
    assert _run(tmp_path, "tests/verify/route/test_v_U157.py", 'def t():\n    assert False, "Test not yet implemented: need X"\n', "verify") == "rc=0"


def test_stub_text_in_tree_is_found(tmp_path):
    assert _run(tmp_path, "tests/verify/a/test_v_X.py", "# This is a placeholder test structure\n", "one") == "rc=0"


def test_real_test_is_not_a_stub(tmp_path):
    assert _run(tmp_path, "tests/verify/a/test_v_Y.py", "def t(call):\n    assert call.run('a') == 1\n    assert False, 'only on a bad branch'\n", "verify") == "rc=1"


def test_card_scope_gives_the_verdict_before_the_model():
    body = YML[YML.index("card_scope() {"):YML.index("ok=0; skip=0; bad=0")]
    assert "stub_contract" in body and "echo stub_test" in body
