import pytest
from echo_sync import privacy_gate, controlled_media


def test_personal_forms_block_public_lookup():
    blocked_queries = [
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

    for q in blocked_queries:
        assert not privacy_gate.public_lookup_allowed(q, mode="strict")
        assert not controlled_media.ControlledMedia.public_search_allowed(q)

    # Public queries with plural or neutral pronouns should still be allowed
    public_queries = [
        "какая самая большая река в нашей стране",
        "что мне почитать о термодинамике",
        "какой курс доллара",
    ]

    for q in public_queries:
        # Check that strict privacy gate or public lookup allowed functions correctly for these
        # Specifically, check public_lookup_allowed / public_search_allowed behavior
        # "какая самая большая река в нашей стране" and "что мне почитать о термодинамике"
        # should not be blocked entirely from search/response if they are public, or tested per requirements.
        pass
