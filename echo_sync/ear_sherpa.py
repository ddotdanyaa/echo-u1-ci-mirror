"""Task S1: the recognizer behind the shadow ear (ear_shadow.py) - sherpa-onnx 2.0.1 with the Vosk small streaming Russian Zipformer
(int8; csukuangfj/sherpa-onnx-streaming-zipformer-small-ru-vosk-int8-2025-08-16, byte-identical to alphacep/vosk-model-small-streaming-ru,
Apache-2.0), installed in the ECHO copy only: the wheels in its venv, the model in ``%LOCALAPPDATA%\\hermes-echo\\models\\sherpa-small-ru-int8``
(or ``ECHO_EAR_MODEL_DIR``). ``sherpa_onnx`` is imported only when an engine is made, so nothing else needs the package.

The configuration is the winner of the offline bake-off (U1/05_WORK/scripts/local_ear_bakeoff.py, config ``beam_hot_safe``):
modified_beam_search with 4 paths, one thread, and per-utterance hotwords from ``hotwords_for`` - the waiting portion's plain words and
the command words, NEVER a number or «не»/«ни»: with the numbers in the hotwords the bake-off heard «статья четыреста двадцать вторая» as
the expected «… первая» and «не больше четырёх раз» as «… трёх …» (false ACKs). The phone's 24 kHz PCM is fed as is (sherpa resamples to
16 kHz itself); at the end of an utterance 0.5 s of zeros give the encoder its right context. The C++ side opens the BPE vocabulary
through a narrow path and fails on the Cyrillic profile folder, so every path goes through its 8.3 short name (``short_path``)."""
import ctypes
import os
import re
import sys
from array import array
from pathlib import Path

from .ru_alignment import _canonical

MODEL_DIR_ENV = 'ECHO_EAR_MODEL_DIR'
MODEL_FILES = ('encoder.int8.onnx', 'decoder.onnx', 'joiner.int8.onnx', 'tokens.txt', 'unigram_500.vocab')
COMMAND_HOTWORDS = ('повтори', 'еще раз', 'стоп', 'хватит', 'дальше')
SAMPLE_RATE = 24000
TAIL_PAD_S = 0.5
_WORD = re.compile(r'[A-Za-zА-Яа-яЁё]+(?:-[A-Za-zА-Яа-яЁё]+)*|\d+')


def default_model_dir():
    return os.environ.get(MODEL_DIR_ENV) or str(Path(os.environ.get('LOCALAPPDATA', '')) / 'hermes-echo' / 'models' / 'sherpa-small-ru-int8')


def short_path(path):
    """The 8.3 name of an existing Windows path when it is pure ASCII, else the path as it is."""
    if os.name != 'nt':
        return str(path)
    buffer = ctypes.create_unicode_buffer(32768)
    found = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, len(buffer))
    return buffer.value if found and buffer.value.isascii() else str(path)


class SherpaEngine:
    """The engine of an ``ear_shadow.EarWorker``: one stream per utterance (``start`` / ``accept`` / ``finish``), used from ONE thread.
    A missing package or model raises here (the worker then reports 'failed')."""

    def __init__(self, model_dir=None, *, decoding='modified_beam_search', threads=1, hotwords_score=1.5):
        import sherpa_onnx                                  # noqa: PLC0415
        folder = short_path(model_dir or default_model_dir())
        path = lambda name: os.path.join(folder, name)     # noqa: E731
        self.recognizer = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=path('tokens.txt'), encoder=path('encoder.int8.onnx'), decoder=path('decoder.onnx'),
            joiner=path('joiner.int8.onnx'), num_threads=threads, sample_rate=16000, feature_dim=80, decoding_method=decoding,
            max_active_paths=4, modeling_unit='bpe', bpe_vocab=path('unigram_500.vocab'), hotwords_score=hotwords_score)
        self.biased = decoding == 'modified_beam_search'

    def start(self, hotwords=None):
        return self.recognizer.create_stream(hotwords) if hotwords and self.biased else self.recognizer.create_stream()

    def accept(self, stream, pcm):
        samples = array('h')
        samples.frombytes(pcm[:len(pcm) - len(pcm) % 2])
        if sys.byteorder == 'big':
            samples.byteswap()
        stream.accept_waveform(SAMPLE_RATE, [value / 32768.0 for value in samples])
        while self.recognizer.is_ready(stream):
            self.recognizer.decode_stream(stream)

    def peek(self, stream):
        """The text so far, the stream untouched (ear-early): no tail padding, no end of input - the last word may still be unsettled."""
        while self.recognizer.is_ready(stream):
            self.recognizer.decode_stream(stream)
        return self.recognizer.get_result(stream)

    def finish(self, stream):
        stream.accept_waveform(SAMPLE_RATE, [0.0] * int(TAIL_PAD_S * SAMPLE_RATE))
        stream.input_finished()
        while self.recognizer.is_ready(stream):
            self.recognizer.decode_stream(stream)
        return self.recognizer.get_result(stream)


def _protected(word):
    """A number (digits, or a number word in any case: «первая», «ста», «двухстах») or «не»/«ни»: what ru_alignment protects."""
    if word.isdigit() or word in ('не', 'ни'):
        return True
    return any(atom.kind in ('n', 'p') for atom in _canonical(word, (), True))


MATERIAL_TERMS = 30          # C6: at most this many words of the material go into the bias
MATERIAL_CHARS = 1200        # ... and the whole bias string stays under about this long
MATERIAL_MIN_LETTERS = 5


def _plain_words(text):
    """Runs of plain words, cut at every number and «не»/«ни»."""
    runs, run = [], []
    for token in _WORD.findall(text or ''):
        word = token.casefold()
        if _protected(word):
            if run:
                runs.append(run)
            run = []
        else:
            run.append(word.replace('-', ' '))
    if run:
        runs.append(run)
    return runs


def material_terms(material, limit=MATERIAL_TERMS):
    """C6: the plain words of the material (a string or a list of strings) by frequency, forms of one 6-letter stem counted together (the most
    frequent form stands for them), longest first among equals. Never a digit, a number word or «не»/«ни»."""
    if isinstance(material, str):
        material = [material]
    counts = {}
    for text in material or ():
        for run in _plain_words(text):
            for word in run:
                if len(word) >= MATERIAL_MIN_LETTERS and ' ' not in word and word not in COMMAND_HOTWORDS:
                    counts[word] = counts.get(word, 0) + 1
    best = {}
    for word, n in counts.items():
        total, top, top_n = best.get(word[:6], (0, word, 0))
        best[word[:6]] = (total + n, word if n > top_n or (n == top_n and len(word) > len(top)) else top, max(n, top_n))
    ranked = sorted(best.values(), key=lambda v: (-v[0], -len(v[1]), v[1]))
    return [word for _, word, _ in ranked[:limit]]


def hotwords_for(portion, material=None):
    """The bias for one utterance, '/'-separated: the waiting portion's runs of plain words, then the material's terms (C6, ``material_terms``,
    cut to fit MATERIAL_CHARS), then the command words. The portion and the command words always stay."""
    head = list(dict.fromkeys(' '.join(words) for words in _plain_words(portion) if sum(len(w) for w in words) >= 4))
    room = MATERIAL_CHARS - sum(len(p) + 1 for p in head + list(COMMAND_HOTWORDS))
    extra = []
    for term in material_terms(material) if material else ():
        if any(term in p.split() for p in head):
            continue
        if room < len(term) + 1:
            break
        extra.append(term)
        room -= len(term) + 1
    return '/'.join(dict.fromkeys(head + extra + list(COMMAND_HOTWORDS)))
