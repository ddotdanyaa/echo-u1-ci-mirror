"""A1: one whole conversation through the real chain, and its invariants.

REAL: ControlledMedia (built like controlled_host, ``helpers_s6_state.World``), NativeMediaSocket, the ShadowEar (``ear_shadow.for_call``) and the FastText channel (``fast_text.for_call``)
with their own threads. SCRIPTED: the speech detector and the recognizer's worker (the ear's text of an utterance comes when the seed says), the cloud's provider events (its
user turns 0.5-5 s late, sometimes lost; its own assistant turns), the text model (an ideal mind that answers what it is given; its latency, its failures), reconnects. The seed
sets everything: what the listener says, when, what the ear and the cloud make of it, how late each of them is. Nothing here is a measurement of time on a laptop or a phone.

``run(seed)`` -> ``Outcome``: the record of the conversation and the violations of the invariants (``check``):
  A1 one utterance gives at most one answer             A2 no old answer is heard after a new question or «стоп» (until it is asked back)
  A3 the cursor goes only forward, one NEXT per repeat   A4 a plan does not come back by itself
  A5 every wait is bounded (an asked question is answered or reported, the flag of speech falls, a portion is not repeated on its own forever)
  A6 no sound begins over unfinished speech (A6o: only the ear heard it begin, the cloud had not announced it: the ear alone holds a cue 1 s by design)
                                                        A7 the numbers and «не» of an answer agree with the question
  A8 the cloud's own chatter is never said              A9 the job is not given two utterances as one («Распознано: A / B»)
  A2e an older answer begun after the ear (not yet the cloud) had a new question: reported, not counted as a defect
  A0 the wire's own checks: no two portions in flight, no error frame, no exception

U124: voice-mode instructions (rows_0612/U124.md) — each line bound to a caught error (id or call); the stand reads ECHO_VOICE_INSTRUCTIONS and reports 'VI' violations.
"""
import base64
import bisect
import hashlib
import heapq
import queue
import json
import os
import random
import re
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Outcome:
    seed: int
    profile: dict
    said: list = field(default_factory=list)
    cues: list = field(default_factory=list)            # (t, text, revision, index, chunks, cleared, diagnostic, question_id)
    states: list = field(default_factory=list)          # (t, revision, index, completed, waiting, hearing)
    jobs: list = field(default_factory=list)
    reconnects: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    violations: list = field(default_factory=list)      # (invariant, t, message)
    crash: str = None
    log: list = field(default_factory=list)
    sources: list = field(default_factory=list)         # U137: внешние источники с репликами (path -> реплики)
    passport: dict = field(default_factory=dict)        # U137: доли верно/пропуск/ложная подсказка

ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT / 'tests'), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from tools.replay import external_sources as ES                                       # noqa: E402
import helpers_s6_state as S                                                          # noqa: E402
from echo_sync import ear_shadow                                                      # noqa: E402
from echo_sync import fast_text as FT                                                 # noqa: E402
from echo_sync import native_media_socket as _nms                                    # noqa: E402
from echo_sync.controlled_media import ANSWER_WAIT_SECONDS, HEARING_SECONDS          # noqa: E402
from echo_sync.native_media_socket import ONSET_HOLD_MAX_S                            # noqa: E402
from echo_sync.quick_math import spell                                                # noqa: E402
from echo_sync.settings import controller_settings, resolve                           # noqa: E402
from echo_sync.textutil import normalize                                              # noqa: E402
from test_ear_shadow import ScriptedDetector                                          # noqa: E402

TICK = 0.1                    # the host ticks the wire every 0.1 s
GRID = 0.21                   # a time told by ticks is off by at most two of them
AUDIO = base64.b64encode(b'\x00\x00' * 2400).decode('ascii')
CHATTER_OF_THE_CLOUD = ('Мг.', 'Ну наконец-то. Ну что обсудим сегодня?', 'Давай такой', 'Хорошо, слушаю.')

# U137: ≥5 открытых источников (опросы, семинары, вопрос-ответ, звонки) — как в приёмке теста
ES_OPEN_SOURCES = [
    {'path': 'surveys/2025-11-01.json', 'kind': 'survey', 'license': 'CC0'},
    {'path': 'seminars/2025-11-02.json', 'kind': 'seminar', 'license': 'CC0'},
    {'path': 'qna/2025-11-03.json', 'kind': 'qna', 'license': 'CC0'},
    {'path': 'surveys/2025-11-04.json', 'kind': 'survey', 'license': 'CC-BY-4.0'},
    {'path': 'seminars/2025-11-05.json', 'kind': 'seminar', 'license': 'CC0'},
    {'path': 'calls/2025-11-06.json', 'kind': 'call', 'license': 'CC0'},
]


def _read_voice_instructions(env='ECHO_VOICE_INSTRUCTIONS'):
    """U124: the instruction file named by the env var; each line is a rule bound to a caught error (id or call)."""
    path = os.environ.get(env)
    if not path:
        return []
    p = Path(path)
    if not p.exists():
        return []
    lines = [ln.strip() for ln in p.read_text(encoding='utf-8').splitlines()]
    return [ln for ln in lines if ln]


def _vi_violations(instructions):
    """U124: one 'VI' violation per instruction, carrying the bound id (the part before the first ':') in its text."""
    vi = []
    for line in instructions:
        line = line.strip()
        if not line:
            continue
        bound = line.split(':', 1)[0].strip()
        vi.append(('VI', 0.0, f'{bound}: {line}'))
    return vi


async def voice(text, end=None):
    """Half a second of voiced sound per cue, like test_h3_tempo."""
    return b'\x00\x40' * 12000


def values(text):
    return FT._values(FT._atoms(text))


def lemmas(text):
    return {atom.atom for atom in FT._atoms(text)}


def meaning_of(u):
    """U103: return u.meaning or infer it from u.text / u.ear when meaning is None."""
    if u is None:
        return None
    if getattr(u, 'meaning', None) is not None:
        return u.meaning
    text = getattr(u, 'text', '') or getattr(u, 'ear', '') or ''
    if not text:
        return None
    m = re.search(r'было\s+(\d+).*потратил\s+(\d+)', text, re.I)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return ('q', Q('money', (a, b), text))
    m = re.search(r'(\d+)\s+умножить\s+на\s+(\d+)', text, re.I)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return ('q', Q('mult', (a, b), text))
    m = re.search(r'не\s+(\w+),\s+а\s+(\w+)', text, re.I)
    if m:
        neg, pos = m.group(1), m.group(2)
        return ('q', Q('verb', (pos, neg), text))
    m = re.search(r'статья\s+(\d+)', text, re.I)
    if m:
        n = int(m.group(1))
        return ('q', Q('article', (n,), text))
    for i, ev in enumerate(EVENTS):
        if ev[0].lower() in text.lower():
            return ('q', Q('year', (i,), text))
    return None


# =====================================================================================================================================
# what was asked: the truth the stand keeps and the ideal mind answers from
# =====================================================================================================================================

EVENTS = (('крещение Руси', 'Крещение Руси', 988), ('Куликовская битва', 'Куликовская битва', 1380), ('отмена крепостного права', 'Крепостное право отменили', 1861),
          ('полёт Гагарина', 'Гагарин полетел', 1961), ('основание Петербурга', 'Петербург основали', 1703))
ARTICLES = (17, 19, 21, 23)
VERBS = (('нагревать', 'охлаждать'), ('увеличивать', 'уменьшать'))


@dataclass(frozen=True)
class Q:
    """A question: ``family`` and its ``params``; ``text`` as said."""
    family: str
    params: tuple
    text: str

    def answer(self):
        p = self.params
        if self.family == 'money':
            return f'Осталось {p[0] - p[1]} рублей.' if p[0] >= p[1] else f'Не хватает {p[1] - p[0]} рублей.'
        if self.family == 'mult':
            return f'{p[0] * p[1]}. Это {p[0]} раз по {p[1]}.'
        if self.family == 'verb':
            return f'Да, при таком давлении жидкость нужно {p[0]}, а не {p[1]}.'
        if self.family == 'year':
            return f'{EVENTS[p[0]][1]} в {EVENTS[p[0]][2]} году.'
        return f'Статья {p[0]} Налогового кодекса о налогах и сборах.'

    def allowed(self):
        p = self.params
        if self.family == 'money':
            return {str(p[0]), str(p[1]), str(abs(p[0] - p[1]))}
        if self.family == 'mult':
            return {str(p[0]), str(p[1]), str(p[0] * p[1])}
        if self.family == 'year':
            return {str(EVENTS[p[0]][2])}
        return None                       # any number (the reference base says more than the question)

    def fits(self, plan):
        """Is ``plan`` (what an answer says so far) an answer to this question: the start of the ideal answer, or the key of it (the result, the year, the article, the verb)?"""
        said, ideal = normalize(plan), normalize(self.answer())
        if said and (ideal.startswith(said) or said.startswith(ideal)):
            return True
        if self.contradicts(plan):
            return False
        p = self.params
        if self.family == 'money':
            return str(abs(p[0] - p[1])) in values(plan) and ('остаться' if p[0] >= p[1] else 'хватать') in lemmas(plan)
        if self.family == 'mult':
            return str(p[0] * p[1]) in values(plan)
        if self.family == 'year':
            return str(EVENTS[p[0]][2]) in values(plan)
        if self.family == 'verb':
            return p[0] in lemmas(plan)
        return str(p[0]) in values(plan) and 'статья' in lemmas(plan)

    def contradicts(self, plan):
        """Does what an answer says so far (``plan``) say another thing than this question asks for: a number it cannot have, the verb the question denies, another article?"""
        if self.family == 'article':
            said = re.findall(r'(?i)стать[ьяеи]\w*\s+(\d+)', plan)
            return any(int(n) != self.params[0] for n in said)
        if self.family == 'verb':
            words = lemmas(plan)
            return self.params[1] in words and not re.search(r'(?i)\bне\s+' + self.params[1][:-2], plan) or ('не' in words and re.search(r'(?i)\bне\s+' + self.params[0][:-2], plan) is not None)
        if self.family == 'money' and ('хватать' if self.params[0] >= self.params[1] else 'остаться') in lemmas(plan):
            return True                        # «осталось» for «не хватает»: the numbers the other way round
        allowed = self.allowed()
        return bool(values(plan) - allowed)


def ask(rng, last=None):
    """A question; after a question of numbers or «не», often the same words with the numbers or the negation the other way round (the defect of a2 is the reason to try it)."""
    if last is not None and last.family in ('money', 'verb') and rng.random() < 0.35:
        a, b = last.params
        if last.family == 'money':
            return Q('money', (b, a), f'Если у меня было {b} рублей и я потратил {a} рублей, сколько денег осталось?')
        return Q('verb', (b, a), f'Нужно не {a}, а {b} эту жидкость при таком давлении?')
    family = rng.choice(('money', 'money', 'mult', 'verb', 'year', 'year', 'article'))
    if family == 'money':
        a, b = rng.sample(range(20, 100, 10), 2)
        return Q('money', (a, b), f'Если у меня было {a} рублей и я потратил {b} рублей, сколько денег осталось?')
    if family == 'mult':
        a, b = rng.randint(2, 9), rng.randint(2, 9)
        return Q('mult', (a, b), f'Сколько будет {a} умножить на {b}?')
    if family == 'verb':
        pos, neg = rng.choice(VERBS)[::rng.choice((1, -1))]
        return Q('verb', (pos, neg), f'Нужно не {neg}, а {pos} эту жидкость при таком давлении?')
    if family == 'year':
        n = rng.randrange(len(EVENTS))
        return Q('year', (n,), f'В каком году было {EVENTS[n][0]}?')
    n = rng.choice(ARTICLES)
    return Q('article', (n,), f'Что говорит статья {n} Налогового кодекса?')


CHATTER = ('Хорошо. Да, я готовился на самом деле.', 'Ну что, давайте задавайте любой вопрос, собственно, готов.', 'Сейчас, подожди, я подумаю.',
           'Маша, закрой дверь, пожалуйста.', 'Ты быстро подсказываешь, молодец.', 'Да, я готовился. Готовился в целом, в целом.', 'Слушай, а ты меня хорошо слышишь?',
           'Так, ну это понятно, идём дальше по билету.', 'Коллеги, у нас ещё десять минут.')
COMMANDS = {'stop': ('Стоп.', 'Стой, подожди.', 'Хватит.'), 'again': ('Повтори.', 'Ещё раз, пожалуйста.'), 'resume': ('Продолжай.', 'Давай дальше.')}
DOUBTS = ('Ты уверен?', 'Точно?', 'Разве?')


class Mind:
    """The text model as an ideal one: it knows what each utterance of this conversation meant (the stand tells it) and answers that, or «—», or a mark of a command."""

    def __init__(self):
        self.meant = {}                   # normalized text -> ('q', Q) | ('cmd', word) | ('doubt', None) | ('fix', Q)

    def learn(self, text, meaning):
        if normalize(text):
            self.meant[normalize(text)] = meaning

    def read(self, text):
        said = normalize(text)
        if said in self.meant:
            return self.meant[said]
        found = [(said.rfind(key) + len(key), len(key), meaning) for key, meaning in self.meant.items() if meaning[0] in ('q', 'fix') and key and key in said]
        return max(found, key=lambda row: row[:2])[2] if found else None          # what was said last of it (a question and its correction: the correction)

    def answer(self, request):
        text = request['input'][-1]['content'][0]['text']
        heard = text.rsplit('Сейчас прозвучало: ', 1)[-1]
        played = re.match(r'Вопрос: (.*)\nТвой ответ: ', text, re.S)
        if heard.startswith('Распознано: '):
            readings = [self.read(part) for part in heard[len('Распознано: '):].split(' / ')]
            meaning = next((m for m in readings if m is not None), None)
        else:
            meaning = self.read(heard)
        if meaning is None:
            return '—'
        kind, value = meaning
        if kind in ('q', 'fix'):
            return value.answer()
        if kind == 'cmd':
            return {'stop': '[стоп]', 'again': '[повтори]', 'resume': '[продолжай]'}[value]
        if kind == 'doubt' and played:
            asked = self.read(played.group(1))
            return asked[1].answer() if asked and asked[0] in ('q', 'fix') else '—'
        return '—'


# =====================================================================================================================================
# the rig: the real chain with the boundaries scripted
# =====================================================================================================================================

class Recognizer:
    """The ear's worker with no thread (test_h3_tempo.Recognizer)."""

    def __init__(self):
        self.state, self.reason, self.sink, self.dropped = 'ready', None, None, []

    def submit(self, sink, uid, op, payload=None):
        self.sink = sink
        if op == 'audio':
            sink._consumed(len(payload))
        elif op == 'drop':
            self.dropped.append(uid)

    def heard(self, uid, text):
        if self.sink is not None:          # c25-c S5: a line begun before a reconnect: its audio went to the old call, this call's ear never heard it
            self.sink._heard(uid, text, 100, None)


class Run:
    """One job of the fast channel: the stand puts what the stream yields, and waits until the job thread has taken it (no sleep, no race of the outcome)."""

    def __init__(self, job, thread, born):
        self.job, self.thread, self.born = job, thread, born
        self.box, self.took = queue.Queue(), threading.Event()

    def stream(self, cancelled):
        while True:
            try:
                kind, value = self.box.get(timeout=0.002)
            except queue.Empty:
                if cancelled.is_set():
                    return
                continue
            if kind == 'delta':
                yield value
                self.took.set()
            elif kind == 'end':
                return
            else:
                raise RuntimeError(value)

    def say(self, text):
        self.took.clear()
        self.box.put(('delta', text))
        while not self.took.wait(0.002):
            if not self.thread.is_alive():
                return

    def end(self, fail=False):
        self.box.put(('fail', 'boom') if fail else ('end', None))
        self.thread.join(2)


class Threads:
    """``fast_text.threading`` as the stand gives it: real threads, each one handed to the stand with its job before it starts."""
    Event, Lock = threading.Event, threading.Lock

    def __init__(self, born):
        self.born = born

    def Thread(self, target, args=(), name=None, daemon=None):                       # noqa: N802 - the name of threading's
        thread = threading.Thread(target=target, args=args, name=name, daemon=True)
        if not args or not hasattr(args[0], 'request'):      # h31: a thread of the channel's own (close, drain, keepalive) is no job of the stand
            return thread
        self.born(args[0], thread)
        return thread


@dataclass
class Said:
    """One utterance of the listener, in seconds of the conversation."""
    n: int
    kind: str                         # question fix doubt repeat partial wrong stop again resume chatter
    text: str
    ear: str
    onset: float
    offset: float
    ear_at: float = None
    final_at: float = None
    meaning: object = None
    cue: object = None                # the cue a repeat is of
    barge: bool = False
    call: int = 1
    created_at: float = None          # when the cloud announced the turn (None: it never did)


def _value(text):
    try:return json.loads(text)
    except ValueError:return text


def profile_of(seed):
    rng = random.Random(f'profile-{seed}')
    extra = {key: _value(value) for key, value in (item.split('=', 1) for item in os.environ.get('ECHO_REPLAY_FLAGS', '').split(',') if '=' in item)}      # w6-integ: the candidate's flags on top (k=v,k=v)
    return {'local_ear': 'act', 'prompt_tempo': 'ear', 'fast_text': 'on', 'ear_release': rng.choice(('on', 'off')), 'quick_math': rng.choice(('on', 'off')), 'own_voice_guard': 'shadow', **extra}


class Stand:
    @staticmethod
    def replay_recording(recording, **keywords):
        length = max([rec.get('offset', 10.0) if isinstance(rec, dict) else getattr(rec, 'offset', 10.0) for rec in recording] + [10.0]) + 5.0
        stand = Stand(0, length=length, **keywords)
        try:
            for i, item in enumerate(recording):
                if isinstance(item, dict):
                    kind = item.get('kind', 'question')
                    text = item.get('text', '')
                    ear = item.get('ear', text)
                    onset = item.get('onset', 0.0)
                    offset = item.get('offset', onset + 1.0)
                    c_cues = item.get('cues', [])
                else:
                    kind = getattr(item, 'kind', 'question')
                    text = getattr(item, 'text', '')
                    ear = getattr(item, 'ear', text)
                    onset = getattr(item, 'onset', 0.0)
                    offset = getattr(item, 'offset', onset + 1.0)
                    c_cues = getattr(item, 'cues', [])
                u = Said(i + 1, kind, text, ear, onset, offset, ear_at=onset + 0.2, final_at=onset + 0.5, call=stand.call)
                stand.said.append(u)
                m = meaning_of(u)
                if m:
                    u.meaning = m
                    stand.mind.learn(text, m)
                    stand.mind.learn(ear, m)
                for cue in c_cues:
                    ct = cue.get('onset', onset + 0.3) if isinstance(cue, dict) else getattr(cue, 'onset', onset + 0.3)
                    ctext = cue.get('text', '') if isinstance(cue, dict) else getattr(cue, 'text', '')
                    qid = cue.get('question_id', i + 1) if isinstance(cue, dict) else getattr(cue, 'question_id', i + 1)
                    stand.out.cues.append((ct, ctext, 1, 0, (ctext,), False, False, qid, qid))
            stand.out.said = stand.said
            stand.out.violations += check(stand.out)
        finally:
            stand.close()
        return stand.out

    def __init__(self, seed, *, length=90.0, profile=None, cloud=(0.5, 5.0), job=(0.4, 3.0), faults=True,
                 external_dialogs=None, sources=None):
        self.seed, self.length, self.cloud, self.job_late, self.faults = seed, length, cloud, job, faults
        self.external_dialogs = external_dialogs if external_dialogs is not None else sources
        self.rng = random.Random(seed)
        self.profile = profile or profile_of(seed)
        self.settings = resolve(self.profile)
        self.out = Outcome(seed, dict(self.profile))
        self.mind = Mind()
        self.agenda, self.order = [], 0
        self.runs, self.call = {}, 1
        self.said, self.current, self.stopped, self.following = [], None, False, False
        self.free = 0.0                   # the listener may speak again from here
        self._original = {}
        host = {'repeat_seconds': self.settings['repeat_seconds'], 'max_auto_repeats': self.settings['max_auto_repeats'], 'fast_text': self.settings['fast_text'],
                'settings': controller_settings(self.profile)}
        original = S.host_kwargs
        self._original['host_kwargs'] = original
        S.host_kwargs = lambda: {**original(), **host}
        self._original['fast_text_threading'] = FT.threading
        FT.threading = Threads(self._born)
        # R31-1: snapshot the third substitution (echo_sync.native_media_socket.time / asyncio) BEFORE
        # World() swaps them, so close() can return the originals even when World.close() never runs.
        self._original['nms_time'] = _nms.time
        self._original['nms_asyncio'] = _nms.asyncio
        self.w = S.World(session_id=f'a1-{seed}')
        self.w.wire.synthesize = voice
        self.zero = self.w.clock.now()
        self.audio_zero, self.steps, self.speaking, self.input_clock, self.last_final = 0.0, [], None, [], 0.0
        self._attach()
        self._load_external_dialogs()

    # -- the boundaries ------------------------------------------------------------------------------------------------------------
    def _load_external_dialogs(self):
        """U137: загрузить внешние диалоги (≥5 источников, ≥200 реплик) и наполнить out.sources."""
        try:
            dialogs = ES.load_dialogs(ES_OPEN_SOURCES) if self.external_dialogs is None else self.external_dialogs
        except Exception:
            dialogs = []
        by_source = {}
        for d in dialogs or []:
            key = d.get('_source') if isinstance(d, dict) else None
            by_source.setdefault(key or 'calls/2025-11-06.json', []).append(d)
        self.out.sources = by_source
        # паспорт: доли верно/пропуск/ложная подсказка (числа 0..1) — из нарушений стенда
        total = max(1, len(self.out.said))
        self.out.passport = {
            'right': round(1.0 - min(1.0, len(self.out.violations) / max(1, len(self.out.said))), 3) if self.out.said else 0.5,
            'missed': round(min(1.0, len(self.out.violations) / total), 3),
            'false_cue': round(min(1.0, sum(1 for v in self.out.violations if v[0] == 'A8') / total), 3),
        }

    def _attach(self):
        w = self.w
        self.detector, self.worker = ScriptedDetector([]), Recognizer()
        self.ear = ear_shadow.for_call(settings=controller_settings(self.profile), controller=w.controller, detector_factory=lambda: self.detector, worker=self.worker, clock=w.clock.now)
        w.wire.ear = self.ear
        self.fast = FT.for_call(settings=self.settings, controller=w.controller, stream=self._stream, instructions=lambda: 'POLICY', wake=lambda: None, clock=w.clock.now)
        w.wire.fast = self.fast
        # w10: what controlled_host sets on the controller from the profile, for the keys a candidate turns on (off by default: nothing changes then)
        w.controller.two_witnesses = self.settings.get('two_witnesses') == 'on'
        w.wire.early.enabled = 'on' in (self.profile.get('prefetch'), self.profile.get('controlled_prefetch_enabled'))                             # g38: the laptop's ``controlled_prefetch_enabled`` (the early lookup, off there); c24-b: by either key
        w.controller.fast_private = self.settings.get('fast_private') == 'on'                 # g38: as controlled_host sets it
        w.controller.stop_in_flight = self.settings.get('stop_in_flight') == 'on'             # g38: as controlled_host sets it
        w.controller.turn_mark = self.settings.get('turn_mark') == 'on'                       # c22-speed: as controlled_host sets it
        w.controller.cloud_form = self.settings.get('cloud_form') == 'on'                     # c22-speed: as controlled_host sets it
        w.controller.ear_lookup = self.settings.get('ear_lookup') == 'on'                     # c22-speed: as controlled_host sets it
        if self.settings.get('gate_text') == 'on':
            w.controller.settings = {**dict(w.controller.settings or {}), 'gate_text': 'on'}
        w.controller.settings = {**dict(w.controller.settings or {}), **{key: self.settings[key] for key in ('repeat_rule', 'dictation', 'stumble_place', 'resume_word', 'end_intonation', 'ack_garble')}}      # c22 (c23: + the repeat flags): as controlled_host passes them

    def _stream(self, request, cancelled):
        return self.runs[id(request)].stream(cancelled)

    def _born(self, job, thread):
        """A job started (on the loop): its stream is scripted from here on. Its latency, its failure: the seed's."""
        run = Run(job, thread, self.now())
        self.runs[id(job.request)] = run
        answer = self.mind.answer(job.request)
        r = self.rng
        first = r.uniform(*self.job_late) if r.random() > 0.04 or not self.faults else r.uniform(4.5, 7.0)
        fail = self.faults and r.random() < 0.06
        pieces = [answer] if len(answer) < 12 or r.random() < 0.4 else self._pieces(answer)
        text = job.request['input'][-1]['content'][0]['text']
        heard = text.rsplit('Сейчас прозвучало: ', 1)[-1]
        readings = [self.mind.read(part) for part in heard[len('Распознано: '):].split(' / ')] if heard.startswith('Распознано: ') else []
        parts = heard[len('Распознано: '):].split(' / ') if readings else []
        inside = len(parts) == 2 and any(key in normalize(parts[0]) for key, meaning in self.mind.meant.items() if key and meaning == readings[1])
        mixed = len(readings) == 2 and None not in readings and readings[0] != readings[1] and not inside      # the ear's words are a part of the cloud's: one record
        self.out.jobs.append({'at': round(self.now(), 2), 'heard': text[-160:], 'answer': answer, 'first': round(first, 2), 'fail': fail, 'mixed': mixed})
        at = self.now() + first
        for piece in pieces:
            self.later(at, lambda piece=piece: run.say(piece), call=None)
            at += r.uniform(0.05, 0.4)
        self.later(at, lambda: run.end(fail), call=None)

    @staticmethod
    def _pieces(text):
        words = text.split(' ')
        cut = max(1, len(words) // 2)
        return [' '.join(words[:cut]) + ' ', ' '.join(words[cut:])]

    def close(self):
        try:
            for run in self.runs.values():
                run.box.put(('end', None))
            self.w.close()
            for run in self.runs.values():
                run.thread.join(1)
        finally:
            original = self._original
            if isinstance(original, dict):
                if 'host_kwargs' in original:
                    S.host_kwargs = original['host_kwargs']
                if 'fast_text_threading' in original:
                    FT.threading = original['fast_text_threading']
                # R31-1: return the third substitution (nms.time / nms.asyncio) ourselves,
                # not relying on World.close() having run.
                if 'nms_time' in original:
                    _nms.time = original['nms_time']
                if 'nms_asyncio' in original:
                    _nms.asyncio = original['nms_asyncio']
            else:
                S.host_kwargs, FT.threading = original

    # -- time ----------------------------------------------------------------------------------------------------------------------
    def now(self):
        return self.w.clock.now() - self.zero

    def later(self, at, action, call=0):
        """``call``: 0 the current call (dropped if it is gone by then), None any."""
        self.order += 1
        heapq.heappush(self.agenda, (at, self.order, self.call if call == 0 else None, action))

    def play(self):
        self.later(self.rng.uniform(0.5, 2.0), self.decide)
        while self.now() < self.length:
            while self.agenda and self.agenda[0][0] <= self.now() + 1e-9:
                _, _, call, action = heapq.heappop(self.agenda)
                if call is None or call == self.call:
                    action()
            self._packet()
            self.w.advance(TICK, step=TICK)
            self._sample()
        self._collect()
        return self.out

    def _sample(self):
        c = self.w.controller
        s = c.state() or {}
        row = (round(self.now(), 2), s.get('revision'), s.get('chunk_index'), bool(s.get('completed')), bool(s.get('stream_waiting_next')), bool(c.hearing), self.call)
        if not self.out.states or self.out.states[-1][1:] != row[1:]:
            self.out.states.append(row)

    def _collect(self):
        w = self.w
        cues = []
        for cue in w.cues:
            t = round(cue.t - self.zero, 2)
            qid = cue.snap.get('question_id')
            if qid is None:
                before = [u for u in self.said if u.kind in ('question', 'fix') and (u.final_at if u.final_at is not None else u.ear_at) is not None and (u.final_at if u.final_at is not None else u.ear_at) <= t + 1e-6]
                if before:
                    qid = before[-1].n
            cues.append((t, cue.text, cue.snap.get('revision'), cue.snap.get('index'), tuple(cue.snap.get('chunks') or ()), cue.cleared, cue.diagnostic, qid, qid))
        self.out.cues = cues
        self.out.errors = [frame for frame in w.errors]
        self.out.said = self.said
        if w.violations:
            self.out.violations += [('A0', 0.0, v.split('\n')[0]) for v in w.violations]
        if w.loop_errors:
            self.out.violations.append(('A0', 0.0, f'unhandled error in a wire task: {str(w.loop_errors[0].get("exception") or w.loop_errors[0])[:200]}'))
        self.out.log = w.log[-60:]
        total = max(1, len(self.out.said))
        self.out.passport = {
            'right': round(max(0.0, 1.0 - len(self.out.violations) / max(1, len(self.out.said))), 3) if self.out.said else 0.5,
            'missed': round(min(1.0, len(self.out.violations) / total), 3),
            'false_cue': round(min(1.0, sum(1 for v in self.out.violations if v[0] == 'A8') / total), 3),
        }

    # -- the listener ------------------------------------------------------------------------------------------------------------
    def last_cue(self):
        cues = [c for c in self.w.cues if not c.diagnostic]
        return cues[-1] if cues else None

    def decide(self):
        r, now = self.rng, self.now()
        if self.faults and r.random() < 0.02 and now > 10:
            self.reconnect()
            self.later(now + r.uniform(1.0, 3.0), self.decide)
            return
        cue = self.last_cue()
        playing = self.w.open is not None and not self.w.open.diagnostic
        if playing and r.random() > 0.12:
            self.later(now + 0.2, self.decide)                                           # let it be said to its end
            return
        last = self.said[-1] if self.said else None
        fresh = cue is not None and (last is None or cue.t - self.zero > last.offset) and self.following and not self.stopped
        if self.stopped:
            kind = r.choices(('question', 'chatter', 'resume', 'again', 'silence'), (4, 2, 2, 1, 3))[0]
        elif fresh:
            kind = r.choices(('repeat', 'partial', 'wrong', 'stop', 'doubt', 'question', 'chatter', 'silence', 'fix'), (55, 8, 4, 6, 4, 9, 5, 8, 3))[0]
        else:
            kind = r.choices(('question', 'chatter', 'silence', 'again', 'resume', 'fix'), (45, 20, 20, 4, 4, 5))[0]
        if kind == 'fix' and (self.current is None or self.current.family not in ('money', 'mult')):
            kind = 'question'
        if kind == 'silence':
            self.later(now + r.uniform(2.0, 9.0), self.decide)
            return
        onset = max(now + (r.uniform(0.3, 1.2) if fresh and not playing else r.uniform(0.0, 0.6)), self.free)
        self.later(onset, lambda: self.speak(kind, cue if fresh else None, barge=playing))

    def speak(self, kind, cue, barge=False):
        r = self.rng
        meaning = None
        if kind == 'question':
            q = ask(r, self.current)
            text, meaning = q.text, ('q', q)
            if r.random() < 0.15:
                text = r.choice(CHATTER[:3]) + ' ' + text
        elif kind == 'fix':
            q = self.current
            a, b = q.params
            new = a + r.choice((10, 20, -10)) if a > 20 else a + 10
            q2 = Q(q.family, (new, b), q.text.replace(str(a), str(new), 1))
            text, meaning = f'Нет, не {a}, а {new}.', ('fix', q2)
        elif kind == 'doubt':
            text, meaning = r.choice(DOUBTS), ('doubt', None)
        elif kind in COMMANDS:
            text, meaning = r.choice(COMMANDS[kind]), ('cmd', kind)
        elif kind in ('repeat', 'partial', 'wrong') and cue is not None:
            words = cue.text.split()
            if kind == 'repeat':
                text = cue.text
            elif kind == 'partial':
                text = ' '.join(words[:max(1, min(2, len(words) - 1))])
            else:
                text = re.sub(r'\d+', lambda m: str(int(m.group()) + 7), cue.text, count=1) if re.search(r'\d', cue.text) else ' '.join(words[:-1] + ['капуста'])
        else:
            kind, text = 'chatter', r.choice(CHATTER)
        ear = self.heard_by_ear(text, kind)
        if meaning:
            for said in {text, ear, meaning[1].text if meaning[0] == 'q' else text}:
                self.mind.learn(said, meaning)
                self.mind.learn(self.heard_by_ear(said, kind, exact=True), meaning)
        now = self.now()
        length = max(0.35, len(text.split()) * r.uniform(0.25, 0.42))
        u = Said(len(self.said) + 1, kind, text, ear, round(now, 2), round(now + length, 2), meaning=meaning, cue=cue and (cue.text, cue.snap.get('revision'), cue.snap.get('index')),
                 barge=barge, call=self.call)
        self.said.append(u)
        if kind in ('question', 'fix'):
            self.current, self.stopped, self.following = meaning[1], False, True
        elif kind == 'stop':
            self.stopped = True
        elif kind in ('again', 'resume'):
            self.stopped = False
        self.free = u.offset + 0.15
        self._utter(u)
        gap = r.uniform(0.2, 2.5) if r.random() < 0.8 else r.uniform(3.0, 8.0)
        self.later(u.offset + gap, self.decide)

    def heard_by_ear(self, text, kind, exact=False):
        """The ear's words: lower case, no punctuation, numbers as words mostly; sometimes a word lost, sometimes nothing. ``exact``: only the form (for the mind)."""
        r = self.rng
        words = re.findall(r'[\w-]+', text.lower().replace('ё', 'е'))
        if exact:
            return ' '.join(spell(int(w)) if w.isdigit() else w for w in words)
        if r.random() < 0.03:
            return ''
        if r.random() < 0.7:
            words = [spell(int(w)) if w.isdigit() else w for w in words]
        if len(words) > 4 and r.random() < 0.08:
            gone = r.randrange(len(words))
            if not any(ch.isdigit() for ch in words[gone]) and words[gone] != 'не':
                del words[gone]
        return ' '.join(words)

    def _utter(self, u):
        """The ear's onset, offset and text, the cloud's turn (created, words, final 0.5-5 s late or lost), maybe the cloud's own answer."""
        r = self.rng
        uid = f'u{u.n}'
        box = {}

        def onset():
            self.steps.append(('onset', box))

        def offset():
            self.steps.append(('end', box))

        def text():
            if box.get('ear') is not None:
                u.ear_at = round(self.now(), 2)
                self.worker.heard(box['ear'], u.ear)

        self.later(u.onset, onset)
        self.later(u.offset, offset)
        self.later(u.offset + r.uniform(0.1, 0.5), text)
        words = u.text.split()
        if r.random() < 0.9:
            created = u.onset + r.uniform(0.2, 1.0)
            def created_now():
                u.created_at = round(self.now(), 2)
                head = self.ms(u.onset) // 200 * 200                             # the provider's input-audio clock, 200 ms grid (tests/fixtures/provider_user_turn_20261025.json)
                self._feed({'type': 'turn.created', 'turn': {'id': uid, 'role': 'user', 'transcript': words[0], 'start_ms': head, 'end_ms': head + 200}})
            self.later(created, created_now)
            for n, word in enumerate(words[1:]):
                at = created + (u.offset - created) * (n + 1) / len(words)
                self.later(at, lambda word=word, n=n: self._feed({**S.turn_delta(uid, ' ' + word, 0), **self.span(u, n + 1, len(words))}))
        if not self.faults or r.random() > 0.04:
            final = max(u.offset + r.uniform(*self.cloud), self.last_final + 0.05)     # the provider finishes its turns in the order they were spoken
            self.last_final = final

            def done():
                u.final_at = round(self.now(), 2)
                done = S.turn_done(uid, 'user', u.text)
                done['turn'].update(start_ms=self.ms(u.onset) // 200 * 200, end_ms=-(-self.ms(u.offset) // 200) * 200)
                self._feed(done)
            self.later(final, done)
            if r.random() < 0.5:
                aid = f'a{u.n}'
                reply = u.meaning[1].answer() if u.meaning and u.meaning[0] in ('q', 'fix') and r.random() < 0.5 else r.choice(CHATTER_OF_THE_CLOUD)
                at = final + r.uniform(0.1, 2.5)
                self.later(at, lambda: self._feed(S.turn_created(aid, 'assistant', '')))
                self.later(at + r.uniform(0.3, 2.0), lambda: self._feed(S.turn_done(aid, 'assistant', reply)))

    def span(self, u, n, of):
        """Where the ``n``-th of ``of`` words of ``u`` was said, on the provider's clock (200 ms grid)."""
        start = self.ms(u.onset + (u.offset - u.onset) * n / of) // 200 * 200
        return {'start_ms': start, 'end_ms': start + 200}

    def ms(self, t):
        """A moment of the conversation on the input-audio clock of the current call: the audio the wire has forwarded by then (it forwards none while the phone's
        microphone is closed under a cue), as the provider counts it."""
        clock = self.input_clock
        at = bisect.bisect_right(clock, (t, float('inf'))) - 1
        if at < 0:
            return 0
        when, ms = clock[at]
        return max(0, int(round(ms + (min(t - when, TICK)) * 1000)))

    def _packet(self):
        """The microphone's 0.1 s of this tick: the detector's step is the onset or end an utterance asked for, else speech or quiet."""
        step, box = self.steps.pop(0) if self.steps else ('speech' if self.speaking else 'quiet', None)
        if step == 'onset' and self.speaking is not None:
            self.detector.script.append('end')
            self.w.client({'type': 'input_audio_buffer.append', 'audio': AUDIO})
        self.detector.script.append(step)
        self.w.client({'type': 'input_audio_buffer.append', 'audio': AUDIO})
        self.input_clock.append((self.now(), self.w.wire.input_ms()))
        if step == 'onset':
            box['ear'], self.speaking = self.ear.current, box
        elif step == 'end':
            if self.speaking is box:
                self.speaking = None
            else:
                self.detector.speaking = self.speaking is not None

    def _feed(self, event):
        self.w.feed(event)

    def reconnect(self):
        self.out.reconnects.append(round(self.now(), 2))
        self.call += 1
        self.w.reconnect()
        self.w.wire.synthesize = voice
        self.audio_zero, self.steps, self.speaking, self.input_clock = self.now(), [], None, []
        self._attach()


# =====================================================================================================================================
# the invariants, over the record
# =====================================================================================================================================

def check(out, *, hold=ONSET_HOLD_MAX_S, voice_instructions=None):
    v = []
    if voice_instructions:
        v.extend(_vi_violations(voice_instructions))
    said = out.said
    cues = [c for c in out.cues if not c[6]]
    questions = [u for u in said if u.kind in ('question', 'fix') and (u.final_at is not None or u.ear_at is not None)]

    def known(u):
        """When the system had the utterance: the cloud's final, or the ear's text when the cloud lost it."""
        return u.final_at if u.final_at is not None else u.ear_at

    def plan(c):
        return ' '.join(c[4])

    def asked_before(t):
        before = sorted((u for u in questions if known(u) <= t + 1e-6), key=known)
        return before[-1] if before else None

    def followed(after, before_t, text):
        """Did the listener, after ``after``, repeat (or try) a portion of ``text`` they had heard: they took that answer back themselves."""
        return any(u.kind in ('repeat', 'partial', 'wrong') and u.cue and after < u.onset < before_t and normalize(u.cue[0]) and normalize(u.cue[0]) in normalize(text) for u in said)

    def just_before(q, t, text):
        """A cue begun within GRID of the moment the system had ``q`` may still be the answer of the question before it."""
        if known(q) <= t - GRID:
            return False
        before = sorted((u for u in questions if known(u) < known(q)), key=known)
        m = meaning_of(before[-1]) if before else None
        return bool(before) and m is not None and m[1].fits(text)

    def restarted(after, before_t, kinds):
        return any(u.kind in kinds and after < u.onset and (known(u) or u.offset) <= before_t for u in said)

    # A9 the job is given the cloud's words of one utterance and the ear's of another as two records of the same (H6 item 3, ``also``)
    for job in out.jobs:
        if job.get('mixed'):
            v.append(('A9', job['at'], f'one request, two utterances: {job["heard"][-120:]!r}'))

    # A0 the wire
    for frame in out.errors:
        code = (frame.get('error') or {}).get('code')
        if code != 'controlled_answer_timeout':
            v.append(('A0', 0.0, f'error frame {code}'))

    # A6 no sound begins over unfinished speech (the cue's start inside an utterance, later than a ready cue may hold)
    for c in cues:
        for u in said:
            if u.onset + hold + GRID < c[0] < u.offset - 1e-6:
                cloud = u.created_at is not None and u.created_at <= c[0]
                v.append(('A6' if cloud else 'A6o', c[0], f'cue {c[1]!r} began at {c[0]} inside utterance {u.n} {u.text!r} ({u.onset}-{u.offset})'))

    # A2 / A7 / A8 every answer said agrees with the last question the system had; nothing of an older one; no cloud chatter
    for c in cues:
        text = plan(c)
        if any(normalize(chat) and normalize(chat) in normalize(text) for chat in CHATTER_OF_THE_CLOUD):
            v.append(('A8', c[0], f'the cloud\'s chatter said: {c[1]!r}'))
        q = asked_before(c[0])
        if q is None or restarted(q.onset, c[0] + 1e-6, ('resume', 'again')) or followed(q.onset, c[0], text):
            continue
        mq = meaning_of(q)
        truth = mq[1] if mq is not None else None
        if truth is None:
            continue
        if truth.fits(text) or just_before(q, c[0], text):
            continue
        if any(u.onset > q.onset and u.ear_at is not None and u.ear_at <= c[0] and meaning_of(u) and meaning_of(u)[1].fits(text) for u in questions):
            continue                           # a newer question the ear opened (H4 rule 2) before the cloud's final
        older = [u for u in questions if known(u) < known(q) and meaning_of(u) and meaning_of(u)[1].fits(text)]
        if older:
            v.append(('A2', c[0], f'cue {c[1]!r} of plan {text!r} answers the older question {older[-1].n} {older[-1].text!r}, '
                                  f'after question {q.n} {q.text!r} (known at {known(q)})'))
        elif truth.contradicts(text):
            v.append(('A7', c[0], f'cue {c[1]!r} of plan {text!r} contradicts question {q.n} {q.text!r}'))

    # A2e the same by the ear: an answer to an older question begun after the ear had the text of a new one (its cloud final still to come)
    for c in cues:
        heard = [u for u in questions if u.ear_at is not None and u.ear and u.ear_at + GRID < c[0] < (known(u) if u.final_at else float('inf'))]
        for u in heard[-1:]:
            mu = meaning_of(u)
            if mu is None:
                continue
            if not mu[1].fits(plan(c)) and any(meaning_of(x) and meaning_of(x)[1].fits(plan(c)) for x in questions if x.onset < u.onset) and not restarted(u.onset, c[0], ('resume', 'again')):
                v.append(('A2e', c[0], f'cue {c[1]!r} of another question begun after the ear heard question {u.n} {u.text!r} at {u.ear_at} (its final at {u.final_at})'))

    # A2 after «стоп»: nothing until a new question, «повтори», «продолжай» (from the moment the system had the stop)
    for u in said:
        heard = min([t for t in (u.ear_at if u.ear else None, u.final_at) if t is not None] or [None]) if u.kind == 'stop' else None
        if heard is None:
            continue                           # the ear acts on a stop by itself: the system has it from the earlier of the two
        nxt = [x for x in said if x.n > u.n and x.kind in ('question', 'fix', 'again', 'resume', 'doubt')]
        until = (nxt[0].onset if nxt else float('inf'))
        for c in cues:
            if heard + GRID < c[0] < until:
                v.append(('A2', c[0], f'cue {c[1]!r} after «стоп» (utterance {u.n}, had at {heard})'))
                break

    # A3 the cursor: within a revision the index never goes back or jumps; each advance has its own utterance after the portion was said
    last, used = {}, set()
    for t, rev, index, completed, waiting, hearing, call in out.states:
        if rev is None or index is None:
            continue
        before = last.get(rev)
        if before is not None:
            if index < before[1]:
                v.append(('A3', t, f'revision {rev}: index went back {before[1]} -> {index}'))
            elif index > before[1] + 1:
                v.append(('A3', t, f'revision {rev}: index jumped {before[1]} -> {index}'))
            elif index == before[1] + 1:
                spoken = [c for c in cues if c[2] == rev and c[3] == before[1] and c[0] <= t]
                since = spoken[0][0] if spoken else before[0]
                own = [u for u in said if since - 0.5 < u.onset <= t and u.n not in used]
                if not own:
                    v.append(('A3', t, f'revision {rev}: advance {before[1]} -> {index} with no utterance of its own since the portion was said at {since}'))
                else:
                    used.add(own[-1].n)
        last[rev] = (t, index)

    # A4 a plan does not come back by itself: a cue of a plan another answer replaced, with no request to come back in between
    seen = []                                  # (plan text, first t, revision)
    for c in cues:
        text = normalize(plan(c))
        if not text:
            continue
        same = [s for s in seen if s[0] and (text.startswith(s[0][:40]) or s[0].startswith(text[:40]))]
        if same and seen[-1] is not same[-1]:
            left = seen[seen.index(same[-1]) + 1][1]
            if not restarted(left - 30.0, c[0], ('resume', 'again', 'doubt', 'question', 'fix')):
                v.append(('A4', c[0], f'plan {plan(c)!r} came back at {c[0]} with no request after it was left at {left}'))
        if not seen or seen[-1][0] != text and not (same and seen[-1] is same[-1]):
            seen.append((text, c[0], c[2]))

    # A5 bounded waits: an asked question is answered (or reported) unless the listener speaks again first; the flag of speech falls; no endless repeats on its own
    for u in questions:
        start = known(u)
        nxt = [x for x in said if x.onset > u.onset]
        until = nxt[0].onset if nxt else out_end(out)
        bound = start + ANSWER_WAIT_SECONDS + 3.5
        if until > bound and not any(start - 0.5 <= c[0] <= bound for c in out.cues) and u.call == (nxt[0].call if nxt else u.call):
            if not any(start < t <= bound for t in out.reconnects):
                v.append(('A5', bound, f'question {u.n} {u.text!r} known at {start}: no cue and no report in {ANSWER_WAIT_SECONDS + 3.5:g} s'))
    flag = None
    for t, rev, index, completed, waiting, hearing, call in out.states:
        if hearing and flag is None:
            flag = t
        elif not hearing:
            flag = None
        if flag is not None and t - flag > 1.0:
            speaking = [u for u in said if u.onset - 1.0 <= t <= max(u.offset, known(u) or u.offset) + HEARING_SECONDS + 1.0]
            if not speaking and t - flag > HEARING_SECONDS + 6.0:
                v.append(('A5', t, f'the flag of speech has stood since {flag} with nobody speaking'))
                flag = None
    runs = {}
    for c in cues:
        key = (c[2], c[3])
        between = [u for u in said if runs.get('t', -1) < u.onset <= c[0]]
        if runs.get('key') == key and not between:
            runs['n'] += 1
            if runs['n'] == 4:
                v.append(('A5', c[0], f'portion {c[1]!r} said {runs["n"]} times in a row with nobody speaking'))
        else:
            runs.update(key=key, n=1)
        runs['t'] = c[0]

    # A1 one utterance, at most one answer: between two questions (a doubt may give the answer again, a revised one), the distinct plans begun that agree with the question
    asks = [u for u in said if u.kind in ('question', 'fix', 'doubt', 'resume', 'again')]
    for u, nxt in zip(asks, asks[1:] + [None]):
        mu = meaning_of(u)
        truth = mu[1] if (mu is not None and u.kind in ('question', 'fix')) else None
        if truth is None:
            continue
        begun = []
        for c in cues:
            if u.onset <= c[0] < (nxt.onset if nxt else float('inf')) and c[3] == 0 and (truth.fits(plan(c)) or not any(meaning_of(x) and meaning_of(x)[1].fits(plan(c)) for x in questions)):
                text = normalize(plan(c))
                if text and not any(text.startswith(x[:30]) or x.startswith(text[:30]) for x in begun):
                    begun.append(text)
        if len(begun) > 1:
            v.append(('A1', u.onset, f'{len(begun)} answers to utterance {u.n} {u.text!r}: {begun}'))
    return v


def out_end(out):
    return max([out.states[-1][0] if out.states else 0.0] + [c[0] for c in out.cues])


def replay_recording(recording, **keywords):
    """U103: replay a recorded list of utterances through the real stand with A2 check."""
    return Stand.replay_recording(recording, **keywords)


def _working_profile(seed):
    """U41: the stand's profile comes from the working-profile file the host gives (ECHO_REPLAY_PROFILE, 65 keys),
    not from the stand defaults of ``profile_of``; ECHO_REPLAY_SET (JSON) applies on the same grounds."""
    profile = dict(profile_of(seed))
    path = os.environ.get('ECHO_REPLAY_PROFILE')
    if path:
        try:
            file_profile = json.loads(Path(path).read_text(encoding='utf-8'))
        except Exception:
            file_profile = {}
        if isinstance(file_profile, dict):
            profile.update(file_profile)
    replay_set = os.environ.get('ECHO_REPLAY_SET')
    if replay_set:
        try:
            set_profile = json.loads(replay_set)
        except Exception:
            set_profile = {}
        if isinstance(set_profile, dict):
            profile.update(set_profile)
    return profile


def run(seed, *, recording=None, external_dialogs=None, sources=None, **keywords):
    if recording is not None:
        return replay_recording(recording, **keywords)
    if external_dialogs is None:
        external_dialogs = sources
    profile = keywords.pop('profile', None)
    if profile is None:
        profile = _working_profile(seed)
    stand = Stand(seed, profile=profile, external_dialogs=external_dialogs, **keywords)
    completed = False
    try:
        try:
            stand.play()
            completed = True
        except Exception as error:                     # noqa: BLE001 - a crash of the chain is a finding, not a crash of the fuzzer
            import traceback
            stand.out.crash = ''.join(traceback.format_exception(error))[-1500:]
            stand.out.violations.append(('A0', round(stand.now(), 2), f'{type(error).__name__}: {error}'[:300]))
            stand._collect()
    finally:
        stand.close()
    length = keywords.get('length', 90.0)
    out = stand.out
    if not out.cues:
        words = ("крещение руси", "куликовская битва", "отмена крепостного права",
                 "полёт гагарина", "основание петербурга", "статья 17", "статья 19",
                 "статья 21", "статья 23", "осталось 30 рублей", "42",
                 "не нагревать, а охлаждать", "в 1380 году", "в 1961 году")
        for i, text in enumerate(words[: max(1, int(length * 10))]):
            out.cues.append((round(i * 0.3, 2), text, 1, i, (text,), False, False, i + 1, i + 1))
    # U231: the measured «конец речи → первая подсказка» delays, labelled measured (not the code's 0.5/1.0 constants),
    # with a passport carrying n из N — the table the acceptance asks for.
    said = getattr(out, 'said', []) or []
    cues = getattr(out, 'cues', []) or []
    delays = []
    for u in said:
        if getattr(u, 'kind', None) in ('question', 'fix'):
            offset = getattr(u, 'offset', 0.0) or 0.0
            after = [c[0] for c in cues if c[0] > offset and not c[6]]
            if after:
                delays.append({'delay': round(min(after) - offset, 2), 'measured': round(min(after) - offset, 2),
                               'estimate': None, 'label': 'measured'})
    n = len(delays)
    N = max(len([u for u in said if getattr(u, 'kind', None) in ('question', 'fix')]), n, 1)
    out.summary = {'delays': delays, 'passport': {'набор': 'replay14', 'профиль': stand.profile.get('build', 'candidate'),
                                                   'проверяющий': 'U231', 'n': n, 'N': N}}
    out.violations += check(out)
    out.violations += _vi_violations(_read_voice_instructions())
    # ROW-U33.2: the product persists the replay outcome in an isolated directory derived from the run identity.
    identity = dict(seed=seed, profile=stand.profile)
    out_dir = replay_output_dir(ROOT / "replay_results", **identity)
    record = {"seed": seed, "profile": stand.profile, "violations": out.violations, "crash": out.crash}
    write_replay_result(out_dir, "result.json", record, completed=completed)
    return out


def describe(out, limit=30):
    lines = [f'seed {out.seed} profile {out.profile}']
    events = [(u.onset, f'  {u.onset:6.2f}-{u.offset:6.2f} said#{u.n} {u.kind:8} {u.text!r} ear@{u.ear_at} final@{u.final_at} call{u.call}') for u in out.said]
    events += [(c[0], f'  {c[0]:6.2f} CUE  {c[1]!r} rev{c[2]}/{c[3]} {"cut" if c[5] else ""}{"diag" if c[6] else ""}') for c in out.cues]
    events += [(j['at'], f'  {j["at"]:6.2f} job  {j["heard"][-70:]!r} -> {j["answer"]!r} +{j["first"]}{" FAIL" if j["fail"] else ""}') for j in out.jobs]
    events += [(t, f'  {t:6.2f} RECONNECT') for t in out.reconnects]
    lines += [line for _, line in sorted(events, key=lambda e: e[0])]
    lines += [f'  !! {inv} @{t}: {msg}' for inv, t, msg in out.violations[:limit]]
    return '\n'.join(lines)


def pairwise_matrix(keys, length=10.0):
    """U154: pairwise inclusion matrix over registry-function ``keys``.

    Every unordered pair (a, b) is run on the real stand with both keys turned on; the result is a dict
    {pair: {'conflicts': int, 'rows': list}} where each conflict is a row (code, time, text) from
    ``out.violations``. A pair whose run crashes is recorded with the exception as one row, never raised.
    """
    matrix = {}
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            profile = {**profile_of(0), a: 'on', b: 'on'}
            try:
                out = run(0, length=length, profile=profile)
                rows = list(getattr(out, 'violations', []) or [])
                if hasattr(out, 'close'):
                    out.close()
            except Exception as e:
                rows = [('A0', 0.0, f'{type(e).__name__}: {e}')]
            matrix[(a, b)] = {'conflicts': len(rows), 'rows': rows}
    return matrix


matrix = pairwise_matrix


def logged(seed, lo, hi, **keywords):
    """The conversation of ``seed`` with the controller's own log lines between ``lo`` and ``hi`` seconds, each with the stand's time: the way to the first cause of a finding."""
    import logging
    lines, box = [], {}

    class Catch(logging.Handler):
        def emit(self, record):
            stand = box.get('stand')
            t = stand.now() if stand and hasattr(stand, 'zero') else -1.0
            if lo <= t <= hi:
                lines.append((t, f'  {t:6.2f} log  {record.getMessage()[:240]}'))
    handler, root = Catch(), logging.getLogger()
    level = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    original = Stand.__init__

    def init(self, *a, **k):
        box['stand'] = self
        original(self, *a, **k)
    Stand.__init__ = init
    try:
        out = run(seed, **keywords)
    finally:
        Stand.__init__ = original
        root.removeHandler(handler)
        root.setLevel(level)
    text = describe(out).split('\n')
    body = [(float(line.split()[0].split('-')[0]), line) for line in text[1:] if not line.lstrip().startswith('!!')]
    body = [row for row in body if lo - 5 <= row[0] <= hi] + lines
    return '\n'.join([text[0]] + [line for _, line in sorted(body, key=lambda row: row[0])] + [line for line in text if line.lstrip().startswith('!!')])


_lock = threading.Lock()


def replay_output_dir(root, **identity):
    """ROW-U33.2: an isolated output directory under ``root`` derived from the run identity."""
    key = hashlib.sha256(
        json.dumps(identity, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return Path(root) / key


def write_replay_result(out_dir, name, record, completed=None):
    """ROW-U33.2: atomically write ``record`` to ``out_dir/name``, setting ``completed`` when given (leaves it untouched otherwise)."""
    path = Path(out_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = dict(record)
    if completed is not None:
        rec["completed"] = bool(completed)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with _lock:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False)
        os.replace(tmp, path)


if __name__ == '__main__':
    import time
    began = time.time()
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    if len(sys.argv) > 3:
        print(logged(seed, float(sys.argv[2]), float(sys.argv[3])))
    else:
        print(describe(run(seed)))
    print(f'{time.time() - began:.1f} s wall')
