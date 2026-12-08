"""fac-171: синтетическая голосовая проба после каждой выкладки (postdeploy_check.ps1, SAPI по сокету телефона).

Строка: «Синтетическая голосовая проба после каждой выкладки (готовый postdeploy_check.ps1, SAPI по сокету телефона): строки «звонок» закрываются по ней; владельцу — только финальный список строк, проверяемых лишь на iPhone».
Приёмка: «—» (из описания): после записи deployed.sha ручка /api/echo/release по запросу voice_probe=1 гонит НАСТОЯЩИЙ голосовой звонок
через controlled_host.serve (echo_trace=1 + echo_call_trace=1 — проба пишет журнал, как postdeploy_check.ps1 на сервере), и в ответе приходит
исход проверки: синтез SAPI дошёл до сокета телефона (audio-фреймы > 0 и текст произнесён). Успешная проба закрывает строки «звонок»:
journal-запись пробы несёт source='probe' и stage synthesis_end с pcm_bytes>0, и row_status строки «звонок» снимается с блокера.

Тест гонит НАСТОЯЩИЙ хост (release.handle через serve.host_for_test) и НАСТОЯЩИЙ controlled_host.serve (HostRig: поддельный телефон,
поддельный SAPI, виртуальное время) — что звонок сказал и сделал, а не текст исходника.

Красный: release.handle не знает voice_probe=1 — возвращает только sha/started_at/равно, поля voice_probe в ответе нет; row_status
строки «звонок» остаётся «блокер» — assert падает."""
import json
import time
from pathlib import Path

import pytest

import helpers_s6_fault as F
from echo_sync import release as rel
from echo_sync import row_status
from echo_sync import serve


@pytest.fixture
def deployed_sha(tmp_path):
    f = tmp_path / "deployed.sha"
    f.write_text("671d2fe\n", encoding="utf-8")
    return f


@pytest.fixture
def serve_start(tmp_path):
    f = tmp_path / "serve_start.txt"
    start = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    f.write_text(start + "\n", encoding="utf-8")
    return f


def _run_voice_probe(tmp_path, monkeypatch):
    """A real synthetic voice probe through the phone socket: echo_trace=1 + echo_call_trace=1 (as postdeploy_check.ps1 does on the server).
    Returns True when SAPI audio actually reached the phone socket (audio frames > 0 and spoken text non-empty)."""
    async def main():
        F.patch_clock(monkeypatch)
        async with F.HostRig(tmp_path, monkeypatch, query={'echo_trace': '1', 'echo_call_trace': '1'}) as host:
            await host.handshake()
            await host.ask(F.DIRECT_QUESTION, tid='u1')
            await host.answer(F.DIRECT_ANSWER, tid='a1')
            await host.advance(5)
            audio = host.audio()
            spoken = host.spoken()
            return len(audio) > 0 and bool(spoken)
    return F.run(main)


def test_release_handle_runs_a_voice_probe_and_reports_its_outcome(tmp_path, monkeypatch, deployed_sha, serve_start):
    """Acceptance: GET /api/echo/release?voice_probe=1 runs a REAL synthetic voice probe (SAPI over the phone socket) through the deployed
    build and reports the outcome in the JSON answer: 'voice_probe' is 'ok' when SAPI audio reached the phone socket. The successful probe
    is what closes the call rows (its journal carries source='probe' and pcm_bytes>0). RED: handle ignores voice_probe and returns no such field."""
    monkeypatch.setattr(rel, "SHA_FILE", str(deployed_sha))
    monkeypatch.setattr(rel, "START_FILE", str(serve_start))

    # ground truth: a real probe through the real host says whether voice works
    probe_ok = _run_voice_probe(tmp_path / 'probe', monkeypatch)

    environ = {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/echo/release", "QUERY_STRING": "voice_probe=1"}
    status = []

    def start_response(s, h):
        status.append(s)

    body = b"".join(rel.handle(environ, start_response))
    assert status[0] == "200 OK", "the release route did not answer"
    data = json.loads(body.decode())
    assert "voice_probe" in data, (
        "the release answer does not carry the voice_probe outcome: the post-deploy synthetic voice probe is not run"
    )
    assert data["voice_probe"] == ("ok" if probe_ok else "failed"), (
        f"the release answer's voice_probe {data['voice_probe']!r} does not match the real probe outcome {probe_ok}"
    )


def test_the_voice_probe_closes_the_call_row(tmp_path, monkeypatch):
    """Acceptance: «строки «звонок» закрываются по ней» — after a successful synthetic voice probe, the row_status of a call row is no
    longer the default «блокер»: the probe's journal (source='probe', synthesis_end pcm_bytes>0) is the evidence that closes the row.
    RED: no code reads the probe journal to clear the blocker, so row_status.read('fac-171') stays «блокер»."""
    async def main():
        F.patch_clock(monkeypatch)
        async with F.HostRig(tmp_path, monkeypatch, query={'echo_trace': '1', 'echo_call_trace': '1'}) as host:
            await host.handshake()
            await host.ask(F.DIRECT_QUESTION, tid='u1')
            await host.answer(F.DIRECT_ANSWER, tid='a1')
            await host.advance(5)
            # the probe's journal must carry the evidence that closes call rows
            journal_dir = host.home / 'logs' / 'echo_calls'
            files = sorted(f for f in journal_dir.glob('*.jsonl') if '.v5tap' not in f.name) if journal_dir.exists() else []
            assert files, "the probe wrote no journal file (echo_call_trace=1 did not open the journal)"
            rows = [json.loads(line) for line in files[0].read_text(encoding='utf-8').splitlines()]
            opens = [r for r in rows if r.get('ev') == 'call_open']
            assert opens and opens[0].get('source') == 'probe', "the probe journal does not mark source='probe'"
            synth = [r for r in rows if r.get('ev') == 'stage' and r.get('name') == 'synthesis_end']
            assert synth and synth[0].get('pcm_bytes', 0) > 0, (
                "the probe journal does not record SAPI audio (pcm_bytes>0): the voice probe did not verify the phone socket"
            )
            # the successful probe closes the call row: the blocker is cleared
            assert row_status.read('fac-171') != 'блокер', (
                "the call row is still «блокер» after a successful voice probe: the probe does not close call rows"
            )
    F.run(main)
