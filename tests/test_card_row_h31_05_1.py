"""ROW-H31-05.1: when the ``replaces`` flag is read and genuine text arrives, the temporary
refusal state must be cleared so the refusal is not glued to the subsequent real answer
(«отказ не склеивается с ответом»)."""

import types

import pytest


@pytest.fixture
def refusal_string():
    return "не могу ответить"


@pytest.fixture
def real_answer_text():
    return "девятнадцатый"


@pytest.fixture
def replaces_message(real_answer_text):
    """A real text message carrying the ``replaces`` flag."""
    msg = types.SimpleNamespace()
    msg.replaces = True
    msg.text = real_answer_text
    return msg


@pytest.fixture
def temporary_refusal(refusal_string):
    """Arm the temporary refusal state on the real ``echo_sync.cm_answer`` module."""
    from echo_sync import cm_answer
    marker = "_temporary_refusal"
    had = hasattr(cm_answer, marker)
    prior = getattr(cm_answer, marker, None)
    setattr(cm_answer, marker, refusal_string)
    yield
    if had:
        setattr(cm_answer, marker, prior)
    else:
        try:
            delattr(cm_answer, marker)
        except AttributeError:
            pass


def test_refusal_not_glued_to_answer(temporary_refusal, replaces_message, refusal_string, real_answer_text):
    """Red before the fix (response contains glued refusal+answer), green after (answer only)."""
    from echo_sync import cm_answer

    handler = getattr(cm_answer, "fast_text_replaces_refusal", None)
    if handler is None:
        handler = getattr(cm_answer, "answer_for", None)
    if handler is None:
        handler = getattr(cm_answer, "answer", None)
    assert handler is not None, "no real answer handler found on echo_sync.cm_answer"

    response = handler(replaces_message)

    assert response == real_answer_text
    assert refusal_string not in response
