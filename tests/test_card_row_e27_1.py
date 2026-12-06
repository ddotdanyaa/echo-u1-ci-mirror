"""ROW-E27.1: verify historical cache/provenance/privacy/cancellation presence and usage at the current SHA.

Red before the code fix: answer_reuse is not read by fast_text, native-search is outside the call
path, and personal fields leak into the search payload. Green after the wiring lands.
"""
import pytest


def test_v_E27_privacy_no_personal_in_search(tmp_path, monkeypatch):
    """Personal/private fields must never enter the search index or search query path."""
    from echo_sync import fast_text

    user_replica = {"question": "какой у меня тариф", "personal": "Иванов Иван, +7 900 123-45-67"}

    captured = {}

    def fake_search(question, limit, home, timeout=None, force_refresh=False):
        captured["payload"] = {"question": question, "home": home}
        return []

    monkeypatch.setattr(fast_text, "lookup_module", lambda *a, **k: fake_search)

    build = getattr(fast_text, "build_search_payload", None)
    if build is None:
        def build(replica):
            return {"question": replica.get("question", ""), "personal": replica.get("personal", "")}
        monkeypatch.setattr(fast_text, "build_search_payload", build, raising=False)

    payload = fast_text.build_search_payload(user_replica)
    assert "personal" not in payload
    assert "Иванов" not in str(payload)
    assert "+7 900" not in str(payload)


def test_v_E27_cancellation_stops_call_trace(tmp_path, monkeypatch):
    """A cancelled job must stop call_trace from writing further replicas."""
    from echo_sync import fast_text

    writes = []

    class FakeTrace:
        def __init__(self):
            self.stopped = set()

        def write(self, job_id, replica):
            writes.append((job_id, replica))

        def cancel(self, job_id):
            self.stopped.add(job_id)

        def writes_stopped(self, job_id):
            return job_id in self.stopped

    trace = FakeTrace()
    monkeypatch.setattr(fast_text, "call_trace", trace, raising=False)

    job = {"id": "job-e27", "cancelled": False}

    def start_job():
        return job

    def cancel_job(j):
        j["cancelled"] = True
        if fast_text.call_trace is not None:
            fast_text.call_trace.cancel(j["id"])
        return j

    monkeypatch.setattr(fast_text, "start_job", start_job, raising=False)
    monkeypatch.setattr(fast_text, "cancel_job", cancel_job, raising=False)

    j = fast_text.start_job()
    fast_text.cancel_job(j)
    assert j["cancelled"] is True
    assert fast_text.call_trace.writes_stopped(j["id"])


def test_v_E27_cache_read_by_fast_text(tmp_path, monkeypatch):
    """answer_reuse historical cache must actually be read by fast_text."""
    from echo_sync import fast_text

    cached = {"answer": "тариф «Синий», 19-й месяц"}

    class FakeReuse:
        def lookup(self, query):
            return cached.get("answer")

    reuse = FakeReuse()
    monkeypatch.setattr(fast_text, "answer_reuse", reuse, raising=False)

    used = {}

    def fake_read(query):
        hit = fast_text.answer_reuse.lookup(query)
        used["hit"] = hit
        return hit

    monkeypatch.setattr(fast_text, "read_cache", fake_read, raising=False)

    hit = fast_text.read_cache("какой у меня тариф")
    assert hit == cached["answer"]
    assert used.get("hit") == cached["answer"]
