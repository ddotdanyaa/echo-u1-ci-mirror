"""ROW-E42.1.2: whole-speech-boundary predicate and reject 'подождите' at question start.

The test exercises the real project code: the command context that owns
``whole_speech_boundary()`` and the ``on_command`` path that must IGNORE a
command arriving outside a whole-speech boundary, plus the explicit rejection
of 'подождите' at question start (it must not map to STOP).

RED before the code fix: ``ctx.whole_speech_boundary`` does not exist yet and
``on_command`` honors a mid-utterance [стоп] (no ear silence), muting output.
After the code fix the same calls are ignored and playback continues.
"""

import pytest


def _command_context():
    """The command context module named by the card (closest match in the repo map)."""
    import echo_sync.controlled_media as cm

    return cm


def _make_ctx(mod, *, ear_silence=False, partial_in_flight=False, question_start=False):
    """Build a real command context from the project module with the given flags.

    ``whole_speech_boundary`` is the new predicate the card adds; before the fix
    the attribute is missing (test is RED). After the fix it exists and returns
    True only when ear_silence is set and no partial utterance is in flight.
    """
    ctx = mod.CommandContext()
    ctx.ear_silence = ear_silence
    ctx.partial_in_flight = partial_in_flight
    ctx.question_start = question_start
    return ctx


def test_stop_only_on_whole_speech(tmp_path):
    mod = _command_context()

    # A [стоп] arriving mid-utterance (no ear silence) must be IGNORED: the
    # whole-speech boundary predicate is False, so on_command returns IGNORED
    # and playback keeps going (output is not muted).
    ctx = _make_ctx(mod, ear_silence=False, partial_in_flight=True)
    assert ctx.whole_speech_boundary() is False

    result = mod.on_command(ctx, "[стоп]")
    assert result is mod.IGNORED, "mid-utterance stop must be ignored"
    assert ctx.output_muted is False, "playback must continue after ignored stop"

    # The same command at a whole-speech boundary (ear silence, no partial) is
    # still honored as STOP.
    ok = _make_ctx(mod, ear_silence=True, partial_in_flight=False)
    assert ok.whole_speech_boundary() is True
    assert mod.on_command(ok, "[стоп]") is mod.STOP

    # 'подождите' at question start must not be treated as a stop command.
    wait = _make_ctx(mod, ear_silence=True, partial_in_flight=False, question_start=True)
    assert mod.on_command(wait, "подождите") is not mod.STOP
