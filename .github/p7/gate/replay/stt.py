"""П7: офлайн-распознавание mic.wav (Vosk, малая русская модель) -> реплики [(onset, offset, text)] на часах звонка.
Вход звука: сырой 16-бит моно 24 кГц после 44 байт заголовка (размер в заголовке рекордера может быть 0); ffmpeg приводит к 16 кГц.
Текст наружу не печатается: только возвращается вызывающему."""
import json
import subprocess
from pathlib import Path


def call_clock_start(timeline, channel='mic'):
    """Где файл канала начинается на часах звонка (событие channel в timeline.jsonl; по ключам ev, ch, t)."""
    for line in Path(timeline).read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        if row.get('ev') == 'channel' and row.get('ch') == channel:
            return float(row['t'])
    return 0.0


def transcribe(mic, model_dir, gap=0.6):
    from vosk import KaldiRecognizer, Model, SetLogLevel
    SetLogLevel(-1)
    raw = Path(mic).read_bytes()[44:]
    pcm = subprocess.run(['ffmpeg', '-v', 'quiet', '-f', 's16le', '-ar', '24000', '-ac', '1', '-i', '-', '-f', 's16le', '-ar', '16000', '-ac', '1', '-'],
                         input=raw, capture_output=True, check=True).stdout
    rec = KaldiRecognizer(Model(str(model_dir)), 16000)
    rec.SetWords(True)
    words = []
    for i in range(0, len(pcm), 8000):
        if rec.AcceptWaveform(pcm[i:i + 8000]):
            words += json.loads(rec.Result()).get('result', [])
    words += json.loads(rec.FinalResult()).get('result', [])
    out = []
    for w in words:                                   # слова -> реплики: пауза больше gap начинает новую
        if out and w['start'] - out[-1][1] <= gap:
            out[-1][1], out[-1][2] = w['end'], out[-1][2] + ' ' + w['word']
        else:
            out.append([w['start'], w['end'], w['word']])
    return [tuple(x) for x in out]
