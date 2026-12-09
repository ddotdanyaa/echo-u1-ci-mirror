import asyncio
from echo_sync.native_media_socket import LOCAL_RETRY_FIRST_S
from helpers_spoken_diagnostics import run_host, responses

Q = 'Сколько будет тридцать шесть плюс девять?'
A = 'Сорок пять.'

def test_dead_hand_restores_and_answers_next_question(tmp_path, monkeypatch):
    """
    Verify that the dead hand restores the cloud channel and
    the controller correctly resumes processing questions through it.
    """
    async def body(host):
        # 1. Cloud dies
        host.bridge.inbox.put_nowait(None)
        await host.advance(1)
        
        # 2. Wait for dead hand to restore connection (LOCAL_RETRY_FIRST_S)
        await host.advance(LOCAL_RETRY_FIRST_S + 5)
        
        # 3. Cloud must be back and able to answer the probe
        await host.ask(Q)
        await host.answer(A)
        await host.advance(2)
        
        said = [r['text'] for r in responses(host.ws.frames)]
        assert A in said, f"Cloud did not answer the probe after restoration: {said}"

    run_host(tmp_path, monkeypatch, body, lookup=['ok'], synth=['ok'])
