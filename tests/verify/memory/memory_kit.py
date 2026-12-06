"""V4 kit: what the verify tests of ``tests/verify/memory`` share (the family «memory»: the conversation map, the day before, the quiz).

Nothing here decides anything. It drives the REAL ControlledMedia, the ledger and the card of the model request through ``tests/helpers_night_memory.Call`` (real: ControlledMedia, NativeMediaSocket, the ledger, v6_memory, FastText;
scripted: the cloud's events, the phone, the synthesis and the text model ``mind``, which answers from WHAT THE REQUEST HOLDS alone). No number here is a measurement of a call, a laptop or a phone.
"""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_night_memory as M                                          # noqa: E402,F401
import helpers_s6_state as S                                              # noqa: E402,F401

CHANNEL_ONLY = {'fast_text': 'on'}      # the working profile's channel with NO memory switch at all: the memory is not a flag


def say_raw(call, text, uid):
    """The cloud's turn of exactly these words (``Call.say`` has a scripted shortcut for «А?» that puts an answer into the turn: not used here)."""
    call.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    call.w.feed(S.turn_done(uid, 'user', text))
    call.pump()


def request_asking(call, text):
    """The last request of the call whose question is exactly ``text``, else None."""
    found = [r for n, _, r in call.requests if n == call.calls and M.asked(r).strip() == text]
    return found[-1] if found else None
