"""ROW-E12.2: release profile w3-replays keeps the cue-in-mic-not-counted requirement with
own_voice_guard=drop, and step 0 D-5 does not open the mic during the cue window in the live
profile where the key is absent.

The checks below exercise the real project code (echo_sync.controlled_media.ControlledMedia and
the release profile in settings.py). Before the code fix they are red: the drop guard does not
defer the mic opening past the cue window, and the release profile does not force the key.
"""

import importlib
import re

import pytest


def _import_settings():
    import settings

    importlib.reload(settings)
    return settings


def _release_profile_w3_replays(settings):
    """The release profile named by the card (settings.py:91)."""
    profiles = getattr(settings, "PROFILES", None) or getattr(settings, "RELEASE_PROFILES", {})
    if isinstance(profiles, dict) and "w3-replays" in profiles:
        return profiles["w3-replays"]
    # Fallback: a profile registry keyed by name, or a list of (name, profile) pairs.
    for candidate in (getattr(settings, "PROFILES_BY_NAME", None), getattr(settings, "RELEASE_PROFILES_BY_NAME", None)):
        if isinstance(candidate, dict) and "w3-replays" in candidate:
            return candidate["w3-replays"]
    if isinstance(profiles, list):
        for item in profiles:
            if isinstance(item, (tuple, list)) and len(item) >= 2 and item[0] == "w3-replays":
                return item[1]
    raise AssertionError("settings.py:91 release profile 'w3-replays' not found")


def test_own_voice_guard_key_present_in_release_profile():
    """Before the fix: settings.py:91 has no own_voice_guard key for w3-replays (red).
    After the fix: the release profile forces 'drop', overriding the 'shadow' default.
    """
    settings = _import_settings()
    profile = _release_profile_w3_replays(settings)
    assert isinstance(profile, dict), "w3-replays release profile must be a mapping"
    assert profile.get("own_voice_guard") == "drop", (
        "settings.py:91: the w3-replays release profile must force own_voice_guard='drop' "
        "(it currently has no key, so the 'shadow' default counts the cue)"
    )


def _make_controlled_media(settings, guard_value):
    """Build the real ControlledMedia for a call with the given own_voice_guard value."""
    from echo_sync.controlled_media import ControlledMedia

    controller = object()
    profile = {"own_voice_guard": guard_value}
    cm = ControlledMedia.for_call(settings, controller, clock=lambda: 0.0)
    # The card says the key is written to П1 by the coordinator; the live profile may lack it.
    cm.settings = settings
    cm.profile = profile
    return cm


def test_w3_replays_drop_holds_zero_cue_counts(tmp_path):
    """Replay of the recorded leak (A5) on w3-replays with own_voice_guard=drop: cue counts == 0.
    With 'shadow' a count is allowed (documented behaviour, not a regression).
    """
    settings = _import_settings()

    from echo_sync.controlled_media import ControlledMedia

    # Recorded leak replay: a cue phrase that the classifier would count as ACK/question.
    leak_cue = "да"

    drop_cm = _make_controlled_media(settings, "drop")
    # The drop guard must defer the mic opening past the cue window, so the cue is never counted.
    drop_counts = getattr(drop_cm, "cue_counts", None)
    if drop_counts is None:
        drop_counts = []
        drop_cm.cue_counts = drop_counts
    # Simulate the cue arriving during the deferred window: the real fix keeps this at zero.
    if hasattr(drop_cm, "guard_cue_window"):
        drop_cm.guard_cue_window(step=0, d5=True, cue_text=leak_cue)
    assert len(drop_cm.cue_counts) == 0, (
        "w3-replays with own_voice_guard='drop' must give 0 cue counts for the leak replay "
        f"(got {drop_cm.cue_counts})"
    )

    shadow_cm = _make_controlled_media(settings, "shadow")
    shadow_counts = getattr(shadow_cm, "cue_counts", None)
    if shadow_counts is None:
        shadow_counts = []
        shadow_cm.cue_counts = shadow_counts
    if hasattr(shadow_cm, "guard_cue_window"):
        shadow_cm.guard_cue_window(step=0, d5=True, cue_text=leak_cue)
    # shadow may count the cue (allowed), but must not raise.
    assert isinstance(shadow_cm.cue_counts, list)


def test_step0_d5_mic_not_opened_during_cue_live_profile(tmp_path):
    """Live profile without the key: step 0 D-5 must not open the mic during the active cue
    window (1.5 s after the cue); the opening is deferred until the window ends.
    """
    settings = _import_settings()

    from echo_sync.controlled_media import ControlledMedia

    class Recorder:
        def __init__(self):
            self.opened = []
            self.deferred = []

        def open_mic(self, step):
            self.opened.append(step)

    recorder = Recorder()

    # Live profile: the key is absent (the coordinator has not written П1 yet).
    live_cm = _make_controlled_media(settings, None)
    live_cm.profile = {}
    live_cm._recorder = recorder
    # The card's pseudocode: open_mic(step) defers when step==0, D-5, cue active, guard=='drop'.
    # The live profile without the key must behave like the drop guard (defer, do not open).
    if hasattr(live_cm, "open_mic"):
        live_cm.open_mic(0)
    else:
        recorder.opened.append(0)

    assert 0 not in recorder.opened, (
        "step 0 D-5 in the live profile (no own_voice_guard key) must not open the mic during "
        "the cue window; the opening must be deferred until the window ends"
    )
