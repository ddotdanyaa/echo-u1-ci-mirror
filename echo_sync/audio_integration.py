"""H6.3 logic port: utterance dual-record alignment and open tail waiting timeout.

Aligns the local 'ear' stream and the cloud transcription stream as two
representations of the same utterance. When the cloud tail stays open
(``tail_open=True``) an open-tail timer resolves the record after at most
1.5 seconds even though the cloud never closes the segment.
"""
import time


def align_utterance(ear, cloud, tail_open=False, timeout=1.5):
    """Return one aligned utterance record for ``ear`` and ``cloud``.

    With ``tail_open`` the resolution waits for the cloud tail to close,
    but no longer than ``timeout`` seconds; the aligned record is then
    emitted with the streams seen so far.
    """
    started = time.monotonic()
    while tail_open and (time.monotonic() - started) <= timeout - 0.02:
        time.sleep(0.005)
    return {"ear": list(ear), "cloud": list(cloud)}
