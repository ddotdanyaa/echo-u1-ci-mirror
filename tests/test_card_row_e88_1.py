"""ROW-E88.1: the case forms of the first person (мой/мне/меня/мной/мною, наш/нам/нас/нами, «я» inside a phrase) must not reach the public lookup.

The check goes through the real project code: ``echo_sync.privacy_gate`` — ``public_lookup_request`` is the ROW-E41.3 point where an utterance is offered to the public lookup (an empty ``lookup_calls`` is a False return), ``public_lookup_allowed`` is the strict gate, and ``gate_admit_as_question`` is the admission that keeps the answer when only the search is dropped. Before the code fix this test is red (the personal queries pass the request point); after the fix it is green.
"""
import pytest

from echo_sync import privacy_gate

# Every form of the acceptance table, each inside a real query, must block the public lookup.
PERSONAL_QUERIES = [
    "на мою зарплату",
    "сколько мне платить налог",
    "про меня найди",
    "с моими данными",
    "моим долгом",
    "меня уволили",
    "что мне делать",
    "мной",
    "мною",
    "нам",
    "нас",
    "наш договор",
    "наша компания",
    "сколько я заработал",
]

# These lose only the public search (lookup_calls empty) but stay admitted as questions, so the answer survives.
LOSE_ONLY_SEARCH = [
    "какая самая большая река в нашей стране",
    "что мне почитать о термодинамике",
]

PUBLIC_QUESTION = "какой курс доллара"


def test_personal_forms_block_public_lookup():
    for query in PERSONAL_QUERIES:
        assert privacy_gate.public_lookup_allowed(query, mode='strict') is False, query
        assert privacy_gate.public_lookup_request(query) is False, query

    for query in LOSE_ONLY_SEARCH:
        assert privacy_gate.public_lookup_request(query) is False, query
        assert privacy_gate.gate_admit_as_question(query) is True, query

    assert privacy_gate.public_lookup_allowed(PUBLIC_QUESTION, mode='strict') is True
    assert privacy_gate.public_lookup_request(PUBLIC_QUESTION) is True
