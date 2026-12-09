"""fac-193: контракт маршрута ключей (LiteLLM config + клиенты + секреты в lock). Без сети.

Замеры, на которых стоят пороги: GigaChat ~25 запросов/мин на ключ (все машины), ~10/мин на машину (адрес) по всем
ключам, превышение = зависание машины 7-11 мин; Gemini - квота на проект и модель (прогон 48160959300: quotaId
GenerateRequestsPerDayPerProjectPerModel-FreeTier и GenerateContentInputTokensPerModelPerMinute-FreeTier).
09.12 проба 48184100369: rpm 3 на ключ x 3 ключа = 9 ответов/мин с машины 5 минут, вход ~333 КБ, своих 429 GigaChat 0.
"""
import collections
import pathlib
import re

import pytest
import yaml

GH = pathlib.Path(__file__).resolve().parents[2]
CFG = yaml.safe_load((GH / "litellm" / "config.yaml").read_text(encoding="utf-8"))
MACHINES = int((GH / "ghaw" / "model_machines").read_text().split()[0])
CARD = (GH / "ghaw" / "card_attempt.sh").read_text(encoding="utf-8")
MSWEA = (GH / "ghaw" / "mswea_step.sh").read_text(encoding="utf-8")
LOCKS = {n: (GH / "workflows" / n).read_text(encoding="utf-8")
         for n in ("ghaw-echo-worker.lock.yml", "ghaw-testwriter.lock.yml")}

DEPS = [(d["model_name"], d["litellm_params"]) for d in CFG["model_list"]]
GIGA = [(g, p) for g, p in DEPS if "aistudio.giga.chat" in str(p.get("api_base", ""))]
GEMINI = [(g, p) for g, p in DEPS if str(p.get("model", "")).startswith("gemini/")]
GROUPS = {g for g, _ in DEPS}


def _key_env(p):
    return p["api_key"].split("/", 1)[1]


def test_gigachat_deployments_have_explicit_limits():
    assert GIGA
    for g, p in GIGA:
        assert "rpm" in p and "timeout" in p, (g, p)
        assert p.get("cooldown_time", 10**9) <= 30, (g, p)


def _giga_rpm_per_key():
    s = collections.Counter()
    for _, p in GIGA:
        s[_key_env(p)] += p["rpm"]
    return s


def test_gigachat_keys_in_one_group():
    # 09.12: вторая группа на тех же ключах (бывшая giga) складывала свои rpm с coder и выводила ключ за предел машины
    assert {g for g, _ in GIGA} == {"coder"}, sorted({g for g, _ in GIGA})


def test_gigachat_per_key_all_machines_within_account_limit():
    for k, rpm in _giga_rpm_per_key().items():
        assert rpm * MACHINES <= 27, (k, rpm, MACHINES)  # 25 в минуту на ключ + 10 %


def test_gigachat_per_machine_address_ceiling_for_three_keys():
    # потолок адреса ~10/мин при 3 ключах на машине; 4-й ключ требует разнесения ключей по машинам (бэклог fac-190)
    for k, rpm in _giga_rpm_per_key().items():
        assert rpm * 3 <= 10, (k, rpm)


def test_gemini_deployments_have_explicit_rpm():
    assert GEMINI
    for g, p in GEMINI:
        assert "rpm" in p, (g, p)


def test_gemma_tpm_within_google_input_limit():
    gem = [(g, p) for g, p in GEMINI if "gemma" in p["model"]]
    assert gem
    for g, p in gem:
        assert p.get("tpm", 10**9) <= 15000, (g, p)


@pytest.mark.parametrize("group", ["strong", "strong-pro", "gemini-flash-lite"])
def test_daily_quota_groups_cool_down_for_rest_of_job(group):
    ds = [p for g, p in DEPS if g == group]
    assert ds
    for p in ds:
        assert p.get("cooldown_time", 0) >= 21600, (group, p)


def test_both_google_projects_used_for_each_gemini_model():
    by = collections.defaultdict(set)
    for _, p in GEMINI:
        by[p["model"]].add(_key_env(p))
    for m, keys in by.items():
        assert {"GEMINI_API_KEY", "GEMINI_API_KEY_2"} <= keys, (m, keys)


def test_router_settings_bounded_retries():
    r = CFG["router_settings"]
    assert r["routing_strategy"] == "usage-based-routing-v2"
    assert r["num_retries"] <= 2
    assert r["retry_policy"]["RateLimitErrorRetries"] <= 6
    assert r["allowed_fails_policy"]["RateLimitErrorAllowedFails"] == 0


@pytest.mark.parametrize("section", ["fallbacks", "context_window_fallbacks"])
def test_fallbacks_point_to_existing_groups_without_cycles(section):
    graph = {}
    for item in CFG["router_settings"].get(section, []):
        for src, dst in item.items():
            assert src in GROUPS, src
            for d in dst:
                assert d in GROUPS, (src, d)
                assert d != src, src
            graph[src] = dst
    state = {}

    def visit(n):
        assert state.get(n) != 1, "цикл через " + n
        if state.get(n) == 2:
            return
        state[n] = 1
        for d in graph.get(n, []):
            visit(d)
        state[n] = 2
    for n in graph:
        visit(n)


@pytest.mark.parametrize("name,text", [("card_attempt.sh", CARD), ("mswea_step.sh", MSWEA)])
def test_clients_use_only_proxy_groups(name, text):
    used = set(re.findall(r"openai/([A-Za-z0-9_-]+)", text))
    assert used, name
    assert used <= GROUPS, (name, used - GROUPS)
    for host in ("aistudio.giga.chat", "generativelanguage.googleapis.com", "openrouter.ai", "api.cohere"):
        assert host not in text, (name, host)


def test_mini_client_waits_out_the_minute_window():
    # Прокси не ждёт: предел rpm выбран - 429 за 0,1 с до вызова ключа (проба 48184100369: p50 0,1 с у 429; docs.litellm.ai/docs/routing
    # «There is no wait queue ... handle the 429 in the caller»). 09.12: mini с 3 попытками (ожидание 4+4 с) сдался в 18 из 24 запусков.
    # Повтор клиента бьёт только в местный прокси, к ключу идёт не чаще rpm развёртывания - лавины нет. Ожидание tenacity в mini:
    # wait_exponential(min=4, max=60) - 4, 4, 8, 16, 32, 60...; сумма ожиданий должна перекрыть минуту окна и уложиться в срок ступени.
    m = re.search(r"MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=(\d+)", MSWEA)
    assert m, "не задан MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT"
    waits = [min(max(2 ** i, 4), 60) for i in range(1, int(m.group(1)))]
    assert 60 <= sum(waits) <= 600, waits   # fac-202: 300 -> 600, см. test_starvation_budget
    assert all("rpm" in p for g, p in GIGA), "у каждого ключа GigaChat свой rpm - потолок вызовов к ключу при любых повторах клиента"


@pytest.mark.parametrize("lock", sorted(LOCKS))
def test_every_config_secret_is_passed_to_lock(lock):
    names = set(re.findall(r"os\.environ/([A-Z0-9_]+)", (GH / "litellm" / "config.yaml").read_text(encoding="utf-8")))
    names.discard("LITELLM_MASTER_KEY")  # случайный на задание
    passed = set(re.findall(r"secrets\.([A-Z0-9_]+)", LOCKS[lock]))
    assert names <= passed, sorted(names - passed)


def test_daily_quota_groups_do_not_wait_for_the_minute_window():
    # 09.12: группа, где все развёртывания остывают на сутки (суточная квота Gemini, cooldown_time >= 3600 с), ждала окно минуты
    # общим retry_policy (6 x 10 с) и через повторы Aider - ступень strong шла 1,7-5 мин на карточку без ответа
    per_group = collections.defaultdict(list)
    for g, p in DEPS:
        per_group[g].append(p.get("cooldown_time", 0))
    policy = CFG["router_settings"].get("model_group_retry_policy", {})
    for g, cds in per_group.items():
        if min(cds) >= 3600:
            assert policy.get(g, {}).get("RateLimitErrorRetries") == 0, (g, cds)
