"""fac-202 (круг 2 задачи 2, 09.12): бюджет вызовов машины против спроса её цепочек. Без сети.

Замер волны на 3589255a (5 завершённых прогонов, 7 карточек, журналы gh run view --log):
 - у GigaChat 0 своих 429 на 77 ответов прогона 48335816193, а отказов прокси (RateLimitError, предел rpm развёртывания) 2742;
 - mini-swe-agent у 3 из 7 карточек (U134, U141, U80) снят «итог RateLimitError» через 6,5-9,7 мин из 15: 7 попыток x ожидание 4+4+8+16+32+60 = 124 с;
 - 3 цепочки одной машины на mini зовут модель по 3,0-3,3 раза в минуту (40 шагов за 12-14 мин) = 9-10 в минуту, а предел машины
   rpm 2 x 3 ключа = 6 в минуту.
"""
import pathlib
import re

import yaml

GH = pathlib.Path(__file__).resolve().parents[2]
CFG = yaml.safe_load((GH / "litellm" / "config.yaml").read_text(encoding="utf-8"))
GIGA = [d["litellm_params"] for d in CFG["model_list"] if "aistudio.giga.chat" in str(d["litellm_params"].get("api_base", ""))]
MSWEA = (GH / "ghaw" / "mswea_step.sh").read_text(encoding="utf-8")
K = int((GH / "ghaw" / "batch_k").read_text().split()[0])
MACHINES = int((GH / "ghaw" / "model_machines").read_text().split()[0])
MINI_CALLS_PER_MIN = 3.0   # замер: 40 шагов за 12-14 мин у 3 из 7 карточек
KEYS_ON_RUNNER = 3         # litellm-keys: развёртываний 27 из 36, coder 7 = 3 ключа GigaChat + 4 Gemma


def test_machine_rpm_covers_demand_of_all_chains_on_mini():
    supply = min(p["rpm"] for p in GIGA) * KEYS_ON_RUNNER
    assert supply >= K * MINI_CALLS_PER_MIN, (supply, K)
    assert supply <= 10, supply   # потолок адреса GigaChat (08.12): больше - зависание машины 7-11 мин


def test_fleet_stays_within_account_limit_after_rpm_raise():
    assert min(p["rpm"] for p in GIGA) * MACHINES <= 27   # 25 в минуту на ключ + 10 %


def test_mini_retry_budget_keeps_waiting_most_of_the_stage():
    n = int(re.search(r"MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=(\d+)", MSWEA).group(1))
    waits = [min(max(2 ** i, 4), 60) for i in range(1, n)]   # wait_exponential(min=4, max=60), как в test_key_route
    assert 400 <= sum(waits) <= 600, waits   # срок ступени mini 900 с: ожидание не меньше половины, остаётся время на шаги
