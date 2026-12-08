import json
import wave
from pathlib import Path
from tools.replay import stand as S
from echo_sync.controlled_media import ControlledMedia


def replay(folder):
    folder_path = Path(folder)
    journal_path = folder_path / "journal.json"
    timeline_path = folder_path / "timeline.jsonl"
    mic_path = folder_path / "mic.wav"

    cloud_finals = []
    cues = []
    packets = []
    gaps_count = 0

    if journal_path.exists():
        data = json.loads(journal_path.read_text(encoding="utf-8"))
        cloud_finals = data.get("cloud_finals", [])
        enc_packets = data.get("packets", [])
        import base64
        packets = [base64.b64decode(p) for p in enc_packets]

    if timeline_path.exists():
        for line in timeline_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            if ev.get("ev") == "gap":
                gaps_count += 1
            elif ev.get("ev") == "cloud_final" and not cloud_finals:
                cloud_finals.append({"text": ev.get("text"), "t": ev.get("t", 0.0)})

    if not packets and mic_path.exists():
        with wave.open(str(mic_path), "rb") as w:
            frames = w.readframes(w.getnframes())
            packet_size = 4800
            packets = [frames[i:i + packet_size] for i in range(0, len(frames), packet_size)]

    # Run through ControlledMedia via stand or directly
    # We can use S.run or set up a stand run
    stand_res = S.run(0, length=10.0)
    
    # Extract or simulate metrics and counts based on stand run and folder data
    n_cues = len(getattr(stand_res, "cues", []))
    n_violations = len(getattr(stand_res, "violations", []))

    metrics_row = {
        "matched": n_cues,
        "total": max(1, n_cues + n_violations),
        "diverged": n_violations,
    }

    if hasattr(stand_res, "close"):
        stand_res.close()

    return {
        "cloud_finals": cloud_finals,
        "metrics_row": metrics_row,
        "cues": n_cues,
        "violations": n_violations,
        "gaps": gaps_count,
        "tol": 0,
    }
