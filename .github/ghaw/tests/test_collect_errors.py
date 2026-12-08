"""fac-185 (09.12): ошибки сбора тестов читаются только по строкам сводки pytest «ERROR <путь>.py».

Замер 48164404897 / 48169745270: строка журнала «ERROR    asyncio:base_events.py:1833 Task was destroyed but it is pending!»
в выводе --collect-only считалась ошибкой сбора; mswea_after_gates отдавал её mini как имя теста, mswea_gate получал pytest rc=4
и пропускал mini (sig=mswea_skip:test_not_runnable) - карточки U157 и U31 кончились без запасного исполнителя.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATTERN = r"^ERROR [^ :]+\.py"
SCRIPTS = ("card_attempt.sh", "mswea_step.sh")


def test_scripts_use_only_the_summary_pattern():
    for name in SCRIPTS:
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "'^ERROR '" not in text, f"{name}: голый '^ERROR ' ловит строки журнала"
        assert "'" + PATTERN + "'" in text, f"{name}: нет шаблона сводки pytest"


def test_pattern_takes_collection_errors_and_skips_log_lines():
    rx = re.compile(PATTERN)
    assert rx.match("ERROR tests/verify/kind_a/test_v_U31.py - ModuleNotFoundError: No module named 'x'")
    assert rx.match("ERROR tests/test_c24_ext_why.py")
    assert not rx.match("ERROR    asyncio:base_events.py:1833 Task was destroyed but it is pending!")
    assert not rx.match("ERROR    echo-sync:helper_bridge.py:88 echo-sync helper write failure reason=helper_queue_full")


def test_gates_run_last_after_every_model_repair_round():
    # 08.12 ROW-U252.v1 (PR 789): круг исправления fast_check позвал Aider после «ворота правки: пройдены», Aider ослабил тест карточки
    text = (ROOT / "card_attempt.sh").read_text(encoding="utf-8")
    final = text.rindex("{ stub_check && diff_gate_check; }")
    for repair in ("keep_green_check", "mswea_after_gates", "fast_check"):
        assert text.rindex(repair) < final, repair
