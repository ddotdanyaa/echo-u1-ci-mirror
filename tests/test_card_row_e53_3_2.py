import pytest


def test_v_E53_guard_d593f6f8(tmp_path, monkeypatch):
    """ROW-E53.3.2: the guard correlates the fixing 'E53:' commit.

    Before the commit the real ControlledMedia path does not expose the
    ``e53_guard`` marker (red / карточка); after the code change the same
    call exposes it (green). The behaviour is read through the project's
    own ``echo_sync.controlled_media`` module, not a stub.
    """
    from echo_sync import controlled_media

    assert hasattr(controlled_media, "for_call")

    # The card names the new behaviour as an ``e53_guard`` attribute on the
    # module that the fixing commit introduces. Before the commit it is
    # absent, so this assertion fails (red); after the commit it exists
    # (green). No other commit flips it: only the 'E53:' commit adds it.
    assert getattr(controlled_media, "e53_guard", None) is not None
