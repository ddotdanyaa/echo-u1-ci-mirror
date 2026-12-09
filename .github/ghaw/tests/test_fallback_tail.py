"""fac-197: хвост fallbacks групп Gemini кончается живой группой GigaChat (coder) + разметка исхода по ступеням. Без сети.

Замер (задача 2 «Фабрика», 59 прогонов исполнителя за сутки, 109 попыток, 2749 машино-минут): 866 событий «No deployments available ... Try again in
21600 seconds» в 79 попытках (strong 516, gemini-flash-lite 157, strong-pro 107, coder 0). Суточная квота Gemini (около 20 запросов на модель и проект)
исчерпана, цепочки strong/strong-pro/gemini-flash-lite кончались такими же мёртвыми группами, 429 доходил до Aider, и Aider ждал ~5 мин на попытку
(нижняя граница потерь 443 машино-минуты, 16 %).
Лечение - штатное поле router_settings.fallbacks LiteLLM: хвост цепочки - группа coder (те же развёртывания и счётчики rpm GigaChat, отдельной
группы на тех же ключах нет: она удвоила бы rpm на ключ). Поиск fallbacks у LiteLLM - по группе, вложенные цепочки ограничены max_fallbacks (5).
"""
import json
import pathlib
import re
import shutil
import sys
import subprocess
import os
import time

import pytest
import yaml

GH = pathlib.Path(__file__).resolve().parents[2]
CFG = yaml.safe_load((GH / "litellm" / "config.yaml").read_text(encoding="utf-8"))
RS = CFG["router_settings"]
FB = {next(iter(e)): e[next(iter(e))] for e in RS["fallbacks"]}
DEPS = [(d["model_name"], d["litellm_params"]) for d in CFG["model_list"]]
GIGA_GROUPS = {g for g, p in DEPS if "aistudio.giga.chat" in str(p.get("api_base", ""))}
QUOTA_GROUPS = ["strong", "strong-pro", "gemini-flash-lite"]
CARD = (GH / "ghaw" / "card_attempt.sh").read_text(encoding="utf-8")
AIDER = (GH / "ghaw" / "aider_step.sh").read_text(encoding="utf-8")
MSWEA = (GH / "ghaw" / "mswea_step.sh").read_text(encoding="utf-8")


def _bash():
    for p in (os.environ.get("GIT_BASH"), r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")):
        if p and os.path.exists(p):
            return p
    return None


def _func(text, name):
    m = re.search(r"^%s\(\) \{.*?^\}" % re.escape(name), text, re.M | re.S)
    assert m, name
    return m.group(0)


@pytest.mark.parametrize("group", QUOTA_GROUPS)
def test_quota_group_chain_ends_with_gigachat_group(group):
    chain = FB[group]
    assert chain[-1] == "coder", "хвост %s: %s - после мёртвой суточной квоты Gemini ответ должен идти от GigaChat, а не 429 в Aider" % (group, chain)
    assert "coder" in GIGA_GROUPS


def test_gigachat_has_one_group_only():
    # отдельная группа на тех же ключах удвоила бы rpm на ключ (09.12 она убрана): хвост ссылается на coder, не на новую группу
    assert GIGA_GROUPS == {"coder"}


def test_tail_group_exists_and_chains_bounded():
    groups = {g for g, _ in DEPS}
    for g, chain in FB.items():
        assert g in groups and all(t in groups for t in chain), g
        assert len(chain) == len(set(chain)) and g not in chain, g
    assert RS.get("max_fallbacks", 5) >= 3


def _mock_router(**over):
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")   # без сети: таблица цен из пакета, а не с raw.githubusercontent.com
    litellm = pytest.importorskip("litellm")
    models = []
    for g, p in DEPS:
        mock = "GIGA_OK" if g == "coder" and "aistudio.giga.chat" in str(p.get("api_base", "")) else "litellm.RateLimitError"
        if g == "coder" and "gemini/" in str(p.get("model", "")):
            mock = "litellm.RateLimitError"
        models.append({"model_name": g, "litellm_params": {"model": "openai/mock", "api_key": "x", "mock_response": mock,
                                                          **{k: p[k] for k in ("rpm", "order") if k in p}}})
    kw = {k: v for k, v in RS.items() if k not in ("routing_strategy",)}
    kw.update(over)
    return litellm.Router(model_list=models, **kw)


@pytest.mark.parametrize("group", QUOTA_GROUPS)
def test_dead_gemini_quota_is_served_by_gigachat_in_same_request(group):
    """Все развёртывания Gemini отвечают RateLimitError (суточная квота): запрос группы получает ответ GigaChat без 429 и без ожидания."""
    import asyncio
    r = _mock_router()
    t0 = time.time()
    resp = asyncio.run(r.acompletion(model=group, messages=[{"role": "user", "content": "hi"}]))
    assert resp.choices[0].message.content == "GIGA_OK"
    assert time.time() - t0 < 5, "ожидание повторов: model_group_retry_policy должна отдавать запрос в fallbacks сразу"


def test_coder_itself_still_answers_directly():
    import asyncio
    r = _mock_router()
    resp = asyncio.run(r.acompletion(model="coder", messages=[{"role": "user", "content": "hi"}]))
    assert resp.choices[0].message.content == "GIGA_OK"


# --- разметка исхода по ступеням (port / coder / strong / mini) ---
def test_stage_mark_writes_stage_and_outcome_per_line(tmp_path):
    bash = _bash()
    if not bash:
        pytest.skip("нет bash")
    code = _func(CARD, "stage_mark") + '\nW="%s"; stage_mark port red; stage_mark coder timeout; stage_mark strong green\n' % tmp_path.as_posix()
    subprocess.run([bash, "-c", code], check=True, capture_output=True)
    assert (tmp_path / "stages").read_text(encoding="utf-8").split("\n")[:3] == ["port red", "coder timeout", "strong green"]


def test_every_stage_reports_its_outcome():
    assert re.search(r"stage_mark \"?\$m\"?", _func(AIDER, "aider_code")), "coder/strong: исход после прогона теста в aider_code"
    assert "stage_mark mini" in _func(MSWEA, "mswea_code")
    s0 = _func(CARD, "stage0_try")
    assert "stage_mark port" in s0
    assert "stage_mark strong skip" in _func(AIDER, "code_step")


def _results_py():
    m = re.search(r"python3 -I - \"\$BUNDLE\" /tmp/gh-aw/agent/results\.json <<'PY'\n(.*?)\nPY\n", _func(CARD, "batch_results"), re.S)
    assert m
    return m.group(1)


def _run_results(tmp_path, status, stages):
    b = tmp_path / "bundle"; (b / "1").mkdir(parents=True)
    (b / "n").write_text("1"); (b / "1/id").write_text("ROW-X"); (b / "1/raw_id").write_text("ROW-X.v1")
    (b / "1/title").write_text("t"); (b / "1/order").write_text("1")
    w = tmp_path / "w1"; w.mkdir()
    (w / "status").write_text(status); (w / "stages").write_text(stages)
    if status == "ready":
        (w / "branch").write_text("ghaw/ROW-X"); (w / "files").write_text("a.py")
    res = tmp_path / "results.json"
    src = _results_py().replace('"/tmp/ghaw-c%d"', repr(str(tmp_path / "w%d")))
    subprocess.run([sys.executable, "-I", "-c", src, str(b), str(res)], check=True, capture_output=True)
    return json.loads(res.read_text(encoding="utf-8"))[0]


def test_results_json_has_stage_trail_and_winner(tmp_path):
    r = _run_results(tmp_path, "ready", "port red\ncoder red\nstrong green\nfinal ready\n")
    assert r["stages"] == ["port:red", "coder:red", "strong:green", "final:ready"]
    assert r["won_by"] == "strong"


def test_results_json_failed_card_has_trail_but_no_winner(tmp_path):
    r = _run_results(tmp_path, "failed", "coder timeout\nstrong skip\nmini red\nfinal failed\n")
    assert r["stages"] == ["coder:timeout", "strong:skip", "mini:red", "final:failed"]
    assert r["won_by"] == ""


@pytest.mark.parametrize("group", ["openrouter-free", "cohere"])
def test_daily_tail_groups_do_not_wait_for_minute_window(group):
    # хвост до coder: у групп с суточным пределом (около 50 и 30 запросов) ожидание окна минуты (6 x retry_after 10 с) ничего не вернёт -
    # без нулевых повторов запрос стоял бы 60 с на каждом из них до того, как дойдёт до GigaChat (проба fallbacks на моках, 09.12)
    assert RS["model_group_retry_policy"][group]["RateLimitErrorRetries"] == 0
