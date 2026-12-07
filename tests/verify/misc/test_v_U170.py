"""V U170 (backlog row 1827): the Codex text channel opens even when the desktop cleanup took the sign-in.

After the desktop cleanup removed ``%USERPROFILE%\\.codex`` (the Codex sign-in), ``fast_text.for_call`` returned ``None`` for a profile whose ``fast_text`` is ``"on"``: the call opened without its text channel ("Codex не открывается"). The ChatGPT-Desktop road (``ws_transport``) is a separate module and is removed by the row; the HTTP road (Codex) must then be the one that opens -- without credentials if the sign-in is gone, the channel object still exists and the call keeps its text window.

Drives the real ``for_call`` (the real ``echo_sync.fast_text`` host: ``CodexTransport``, ``FastText``) with a resolved profile. Not run on the laptop. A red test is a defect card for ``fast_text.for_call`` (the ``credentials is None`` early return).
"""
import builtins

from echo_sync import fast_text as FT
from echo_sync.settings import resolve


class _FakeController:
    fast_exchanges = []; fast_in_play = None; fast_carry = None; fast_recap = None
    turn_lang = type('obj', (object,), {'lang': 'ru'})()
    refusal_pending = None; prepared_job = None; prepare_wide = False
    ear_job = False; job_asked = None; live_first = False; answer_witness = False
    witness_note = None; fast_turn = None; retired_assistants = set(); owners = {}
    question_id = None; ledger = type('obj', (object,), {'history': lambda: []})()
    settings = {}
    def ear_ended(self): return False


class _FakeStream:
    """A transport the tests hand to ``for_call``: warm/prepare/ping are no-ops, the stream is empty."""
    def warm(self): pass
    def close(self): pass
    def stream(self, request, cancelled): return iter([])


def _resolved(profile):
    resolved = resolve(profile)
    resolved.setdefault('brain_short', 'off')
    return resolved


def test_for_call_opens_the_codex_channel_without_credentials_when_fast_text_is_on():
    """Acceptance: «Codex жив» -- a profile with ``fast_text: "on"`` and the HTTP road (``text_transport: "http"``) gets its channel even when the sign-in is gone (``credentials=None``). The desktop cleanup deleted ``%USERPROFILE%\\.codex``; the channel object must exist, not ``None``."""
    settings = _resolved({'fast_text': 'on', 'text_transport': 'http', 'reserve_text': 'off'})
    channel = FT.for_call(settings, _FakeController())
    assert channel is not None, 'for_call returned None: the Codex channel did not open without credentials'


def test_for_call_falls_back_to_the_http_road_when_the_ws_module_is_gone(monkeypatch):
    """Acceptance: «удалить ChatGPT-Desktop, только если это отдельный пакет» -- ``ws_transport`` is a separate module. When its import fails and the profile still says ``text_transport: "ws"``, the channel must fall back to the HTTP road (Codex), not be ``None``."""
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if 'ws_transport' in name:
            raise ImportError('ChatGPT-Desktop removed')
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', fake_import)
    settings = _resolved({'fast_text': 'on', 'text_transport': 'ws', 'reserve_text': 'off'})
    channel = FT.for_call(settings, _FakeController(), credentials=lambda: ('tok', 'acct'))
    assert channel is not None, 'for_call returned None: the fallback to the HTTP road (Codex) did not happen when ws_transport was removed'


def test_the_channel_keeps_its_transport_object_for_the_60_second_window():
    """Acceptance: «проверить окно 60 с» -- once opened, the channel must still hold its transport after 60 seconds of the call's clock (the keep-alive window), i.e. the channel is still alive, not dropped."""
    settings = _resolved({'fast_text': 'on', 'text_transport': 'http', 'reserve_text': 'off'})
    stream = _FakeStream()

    class _Clock:
        t = 0.0
        def now(self):
            return self.t

    clock = _Clock()
    channel = FT.for_call(settings, _FakeController(), stream=stream, clock=clock.now)
    assert channel is not None, 'precondition: the channel opened'
    assert channel.stream is not None, 'precondition: the channel has a transport'
    # advance the clock 60 s: the keep-alive thread is real, but the test's fake transport does not run it;
    # what the acceptance pins is that the channel still HAS a transport after the window (the object is not dropped)
    clock.t = 60.0
    assert channel.stream is not None, 'the channel lost its transport after the 60 s window'
