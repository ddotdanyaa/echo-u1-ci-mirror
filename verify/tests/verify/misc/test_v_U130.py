import json
import pytest
import helpers_s6_fault as H

def test_the_umbrella_drives_a_real_call_to_a_duplex_verdict(tmp_path, monkeypatch):
    """Acceptance: «последний звонок 13.11» — the call path the umbrella relies on is alive: 
    a real HostRig call completes a handshake, and the call journal writes a duplex row with a 'full' or 'half' verdict."""
    
    async def one_call():
        async with H.HostRig(tmp_path, monkeypatch) as host:
            await host.handshake()
            await host.ask(H.DIRECT_QUESTION, tid='u130')
            await host.answer(H.DIRECT_ANSWER, tid='a130')
        return host

    host = H.run(one_call)
    
    journal_path = host.home / 'logs' / 'echo_calls'
    journal_files = sorted(journal_path.glob('*.jsonl'))
    assert journal_files, 'the real controller wrote no call journal (logs/echo_calls/*.jsonl)'
    
    rows = [json.loads(line) for line in journal_files[0].read_text(encoding='utf-8').splitlines() if line.strip()]
    duplex = [r for r in rows if r.get('ev') == 'duplex']
    
    assert duplex, f'the real controller call did not write a duplex row to the journal: {[r.get("ev") for r in rows]}'
    
    last_duplex = duplex[-1]
    assert last_duplex.get('verdict') in ('full', 'half'), f'the duplex verdict is not full/half, found: {last_duplex.get("verdict")}. Row: {last_duplex}'
