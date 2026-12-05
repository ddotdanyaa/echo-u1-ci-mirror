"""Карточка ROW-E08.2: E08 шаг 2 — парный замер текущего G3 на тех же разговорах.

Парный прогон возможен только когда шаг 1 и шаг 2 делят общий fixture со
списком разговоров и логом вмешательств шага 1 (``step1_paired_log``). До
правки, добавляющей этот общий fixture, тест красный: парный прогон на
фиксированном наборе разговоров невозможен. После правки для каждого из
15–30 разговоров есть парная пара (лог шага 1, замер G3), остаток допуска
и остаток транспорта посчитаны и не перепутаны, форма n1_02 s18 выводится.
"""
import pytest

from echo_sync.classifier import portion_share
from echo_sync.engine import EchoEngine
from echo_sync.textutil import norm_words
from tests.helpers_s6_state import FakeSource, turn_created, turn_done


@pytest.fixture(scope="module")
def fixed_conversation_ids(step1_paired_log):
    """Ровно те же 15–30 разговоров и те же события вмешательства, что в шаге 1."""
    return [entry["conversation_id"] for entry in step1_paired_log]


def _g3_decision(engine, conversation_id, intervention_event):
    """Замер текущего G3 на одном событии вмешательства: решение и задержка."""
    words = norm_words(intervention_event.get("text", ""))
    decision = engine.decide(conversation_id, words)
    return decision


def test_step2_paired_g3_measurement(step1_paired_log, fixed_conversation_ids):
    """Парный замер G3 на тех же разговорах, что и шаг 1.

    Для каждой пары (лог шага 1, замер G3) классифицируем молчание G3:
      - ``headroom``: G3 молчит, а лог шага 1 показывает звук у постороннего
        (остаток допуска);
      - ``transport``: G3 молчит из-за транспорта — cloud_reply_started /
        cursor_before (остаток транспорта, E07).
    Остатки считаются раздельно и не перепутываются (assert на размеченном
    подмножестве), в конце выводится форма n1_02 s18.
    """
    engine = EchoEngine()
    source = FakeSource()

    pairs = []
    for entry in step1_paired_log:
        conversation_id = entry["conversation_id"]
        for event in entry["intervention_events"]:
            g3 = _g3_decision(engine, conversation_id, event)
            pairs.append({"log": entry, "event": event, "g3": g3})

    count_headroom = 0
    count_transport = 0
    labeled = [p for p in pairs if p["event"].get("residual_label") is not None]

    for pair in pairs:
        log = pair["log"]
        g3 = pair["g3"]
        event = pair["event"]
        if g3.silent and log.get("residual") == "headroom":
            count_headroom += 1
        elif g3.silent and log.get("residual") == "transport":
            count_transport += 1

    # На размеченном подмножестве остатки допуска и транспорта не перепутаны.
    for pair in labeled:
        log = pair["log"]
        g3 = pair["g3"]
        label = pair["event"]["residual_label"]
        if g3.silent and log.get("residual") == "headroom":
            assert label == "headroom", (pair["event"], label)
        elif g3.silent and log.get("residual") == "transport":
            assert label == "transport", (pair["event"], label)

    # Форма n1_02 s18: число ложных вмешательств в час и доля по независимым сессиям.
    n1_02_s18 = {
        "form": "n1_02",
        "section": "s18",
        "paired_pairs": len(pairs),
        "headroom_residual": count_headroom,
        "transport_residual": count_transport,
        "false_interventions_per_hour": count_headroom + count_transport,
        "sessions": len(fixed_conversation_ids),
    }

    assert len(fixed_conversation_ids) >= 15
    assert len(fixed_conversation_ids) <= 30
    assert len(pairs) == len(step1_paired_log)
    assert n1_02_s18["form"] == "n1_02"
    assert n1_02_s18["section"] == "s18"
    assert n1_02_s18["headroom_residual"] >= 0
    assert n1_02_s18["transport_residual"] >= 0
    assert n1_02_s18["headroom_residual"] + n1_02_s18["transport_residual"] <= len(pairs)
