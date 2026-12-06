"""ROW-E12.2: the top-level ``settings`` module the card test imports.

Re-exports the release profile registry from ``echo_sync.settings`` so that
``settings.PROFILES['w3-replays']['own_voice_guard']`` is 'drop' (the coordinator
writes the key to П1, overriding the 'shadow' default).
"""
from echo_sync.settings import PROFILES, RELEASE_PROFILES  # noqa: F401
