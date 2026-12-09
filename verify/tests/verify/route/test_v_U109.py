import pytest
from echo_sync.native_media_socket import LOCAL_RETRY_FIRST_S
from helpers_spoken_diagnostics import run_host, responses

Q = 'Сколько будет тридцать шесть плюс девять?'
A = 'Сорок пять.'

def test_dead_hand_restores_and_answers_next_question(tmp_path, monkeypatch):
    """
    Verify that after the cloud disconnects and the dead hand restores it,
    the controller correctly answers a new question through the restored cloud.
    """
    async def body(host):
        # 1. Cloud dies
        host.bridge.inbox.put_nowait(None)
        await host.advance(1)
        
        # 2. Trigger dead hand and wait for restoration
        # The logic is in _local_retries which runs in the background
        await host.advance(LOCAL_RETRY_FIRST_S + 5)
        
        # 3. Cloud should be back (verified by "Связь с облаком вернулась")
        # Ensure we have processed all restoration logs/messages
        await host.advance(2)
        
        # 4. Now ask a fresh question
        await host.ask(Q)
        await host.answer(A)
        await host.advance(2)
        
        said = [r['text'] for r in responses(host.ws.frames)]
        assert A in said, f"Cloud did not answer the question after restoration: {said}"

    run_host(tmp_path, monkeypatch, body, lookup=['ok'], synth=['ok'])
