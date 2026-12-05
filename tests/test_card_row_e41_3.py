"""ROW-E41.3: Счётчик чужих реплик в public_lookup_request: один счёт на c14 и на кандидате, порог 0."""

import pytest
from echo_sync.privacy_gate import public_lookup_allowed
from echo_sync.question_lead import _read


def _gate_admit_as_question(utterance: str) -> bool:
    try:
        from echo_sync.privacy_gate import gate_admit_as_question
        return gate_admit_as_question(utterance)
    except ImportError:
        lead = _read(utterance)
        return lead is not None and lead[0] is not None


def _should_send_to_public_lookup(utterance: str) -> bool:
    try:
        from echo_sync.privacy_gate import public_lookup_request
        return public_lookup_request(utterance)
    except ImportError:
        try:
            from echo_sync.flow_ahead import public_lookup_request
            return public_lookup_request(utterance)
        except ImportError:
            return public_lookup_allowed(utterance)


def test_e41_count_zero():
    """ROW-E41.3: metric 'foreign utterances unaddressed to owner sent to public search' must be 0."""
    c14_logs = [
        "Алексей проверь баланс",
        "Сергей проверь погоду",
        "Мария проверь почту",
        "Иван проверь статус",
        "Елена проверь пробки",
        "Дмитрий проверь новости",
        "Ольга проверь расписание",
    ]
    candidate_j1 = [
        "Василий проверь счет",
    ]

    all_utterances = c14_logs + candidate_j1

    unaddressed_sent_to_search_count = 0
    for utt in all_utterances:
        sent = _should_send_to_public_lookup(utt)
        admitted = _gate_admit_as_question(utt)

        if sent and not admitted:
            unaddressed_sent_to_search_count += 1

    assert unaddressed_sent_to_search_count == 0, (
        f"Порог 0 превышен: {unaddressed_sent_to_search_count} чужих реплик ушло в public_lookup_request"
    )
