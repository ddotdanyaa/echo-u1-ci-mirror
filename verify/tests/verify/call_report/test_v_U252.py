import asyncio
from echo_sync.helper_bridge import BoundedWriter, HELPER_QUEUE_MAX_BYTES

AUDIO_RATE = 48000  # B/s as per acceptance

def test_U252_queue_limit_is_audio_time_based():
    """The queue limit must be ~3s of audio, not 1 MiB.
    Acceptance: helper_queue_full at <= 3.5s of audio (now 21s).
    """
    # The default max_bytes must be at most 3.5s of audio
    assert HELPER_QUEUE_MAX_BYTES <= int(3.5 * AUDIO_RATE), \
        f"HELPER_QUEUE_MAX_BYTES={HELPER_QUEUE_MAX_BYTES} exceeds 3.5s of audio ({int(3.5 * AUDIO_RATE)} bytes)"

def test_U252_helper_queue_full_within_audio_budget():
    """When the helper does not read, helper_queue_full fires within 3.5s of audio."""
    events = []
    def on_failure(reason):
        events.append(reason)
    
    writer = BoundedWriter(lambda _: None, on_failure=on_failure)
    # Default max_bytes should now be ~3s of audio
    assert writer.max_bytes <= int(3.5 * AUDIO_RATE), \
        f"max_bytes={writer.max_bytes} is too large"
    
    # Feed audio frames: each frame payload is 48000 bytes (1s of audio)
    frame_size = AUDIO_RATE  # 1 second of audio per frame
    total_bytes = 0
    for i in range(10):
        size = len(b'x' * frame_size) + 5
        if writer._queued + size > writer.max_bytes:
            break
        ok = writer.put('A', b'x' * frame_size)
        if not ok:
            break
        total_bytes += size
    
    # After at most 3.5s of audio, the queue should have overflowed
    assert 'helper_queue_full' in events, \
        f"helper_queue_full not triggered; queued {total_bytes} bytes, max={writer.max_bytes}"
    # And it should have happened within the audio budget
    assert total_bytes <= int(3.5 * AUDIO_RATE), \
        f"Queue overflowed at {total_bytes} bytes, exceeds 3.5s audio budget"

def test_U252_no_failure_when_room_available():
    """When frames are small and few, no failure occurs."""
    events = []
    def on_failure(reason):
        events.append(reason)
    
    writer = BoundedWriter(lambda _: None, on_failure=on_failure)
    # Small frame well under the limit
    assert writer.put('A', b'x' * 100)
    assert not events, f"Unexpected failure: {events}"
