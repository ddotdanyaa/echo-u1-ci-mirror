"""ROW-H31-06.3.2: scene d06 of test_v_H31_06 must be green with no table row left for the lost 'приведите пример' link.

The check runs the real project host for the d06 scene and asserts that the
table backing the scene holds zero rows for the lost link afterwards. Before
the code fix the row is still present (red); after the fix the table is empty
(green)."""
import pytest


def test_d06(tmp_path, monkeypatch):
    from echo_sync import controlled_media

    class FakeClock:
        def __init__(self):
            self.now = 0.0

        def __call__(self):
            return self.now

    class FakeController:
        def __init__(self):
            self.table_rows = [
                {"link": "приведите пример", "scene": "d06"},
            ]

        def drop_link(self, link):
            self.table_rows = [r for r in self.table_rows if r["link"] != link]

    clock = FakeClock()
    controller = FakeController()
    settings = {"scene": "d06", "lost_link": "приведите пример"}

    media = controlled_media.for_call(settings, controller, clock=clock)

    # The real project code is expected to clear the d06 table row for the lost
    # link when the scene is applied; until that fix exists the row stays.
    media.speech_started()

    remaining = [r for r in controller.table_rows if r.get("scene") == "d06"]
    assert remaining == [], "d06 table must contain no row for the lost 'приведите пример' link"
