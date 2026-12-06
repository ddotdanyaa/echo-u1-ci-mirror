"""Deterministic text handshake; only accepted question turns can generate an answer.

The private full answer of a chat session is kept in SQLite and cut into spoken portions
(``portioner``). Every heard utterance is classified by the pure ``classifier``; this module
only applies the verdict to the stored state, inside one short transaction per turn.
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import time
import threading
from contextlib import contextmanager
from pathlib import Path


class Graph:
    """Backlog-ID graph (ROW-U24.1): nodes keyed by id, adjacency as dict[str, list[str]],
    and a single-instance registry for the 'hermes-echo' label."""

    def __init__(self) -> None:
        self.nodes: dict = {}
        self.adjacency: dict = {}
        self.registry: set = set()

    def add_node(self, id: str, label: str, files: list[str], tests: list[str]) -> None:
        if label == 'hermes-echo' and 'hermes-echo' in self.registry:
            raise ValueError('duplicate hermes-echo')
        if label == 'hermes-echo':
            self.registry.add('hermes-echo')
        self.nodes[id] = {'files': list(files), 'tests': list(tests), 'label': label}
        self.adjacency.setdefault(id, [])

    def add_edge(self, src: str, dst: str) -> None:
        self.adjacency.setdefault(src, [])
        self.adjacency.setdefault(dst, [])
        if dst not in self.adjacency[src]:
            self.adjacency[src].append(dst)

    def find_by_id(self, id: str) -> dict:
        node = self.nodes[id]
        return {'files': list(node['files']), 'tests': list(node['tests'])}

from .classifier import (ACK, CLARIFY_REPAIR, CORRECTION, Decision, GREETING, IMPERATIVE, NEXT, QUESTION, QUIET, REPEAT, REPLAY, REPAIR_PROMPT, RESUME,
                         STOP)
from .portioner import level_settings, portions
from .first_useful import says_a_number
from .generator import SourcedAnswer, StreamingAnswer, hedged, needs_verification
from .answer_reuse import answer_key
from .settings import resolve
from .textutil import STOPWORDS, WORDS, norm_words, normalize, stems, syllables
from .user_intents import return_topic

SILENT = 'NO_REPLY'  # The explicitly opted-in host profile hides this successful marker.
UNASKED = 'UNASKED'  # A question turn that has not been asked yet.
READY_REPLY = 'Я готов. Задайте вопрос.'
INLINE_GAP = ' … '
# The replays that are a REQUEST to hear the portion («не расслышал», «что?», «как?», a phrase of the clarification list): they end a
# pause like «повтори» (ruling 1). Every other replay is a try at the portion, which a paused answer leaves alone.
EXPLICIT_REPLAYS = frozenset({'replay_hearing_repair', 'attempt_clarification'})
logger = logging.getLogger('echo-sync')

__all__ = ['EchoEngine', 'SILENT', 'IMPERATIVE', 'WORDS', 'chunks', 'conversation_map', 'normalize', 'strip_question_prefix']


def chunks(answer):
    """The classic three-word portions (kept for old callers; the engine uses ``portions`` with the settings)."""
    return portions(answer, {'portion_mode': 'words', 'words_per_portion': 3})


def replay_e091_gaps(path):
    """ROW-E09.1.3: replay the R1-R4 event stream from ``path`` and return the reply state dict.

    Events are processed in file order; the returned state carries the invariants named by the card
    for each gap (cancel/confirm before reply, interrupt holds without playback, a new generation
    replaces the old one and gen permission differs from audio permission).
    """
    events = []
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            line = line.strip()
            if line:
                events.append(line)

    state = {
        'cancel_seen': False,
        'cancel_before_reply': False,
        'reply_seen': False,
        'confirm_seen': False,
        'confirm_before_reply': False,
        'hold_kept': False,
        'played_during_hold': False,
        'interrupt_seen': False,
        'active_generation': None,
        'gen1_replaced': False,
        'gen_permission': None,
        'audio_permission': None,
    }
    seen_reply = False
    held = False
    for event in events:
        if event == 'cancel':
            state['cancel_seen'] = True
            state['cancel_before_reply'] = not seen_reply
        elif event == 'confirm':
            state['confirm_seen'] = True
            state['confirm_before_reply'] = not seen_reply
        elif event == 'reply':
            seen_reply = True
            state['reply_seen'] = True
        elif event == 'hold':
            held = True
        elif event == 'interrupt':
            state['interrupt_seen'] = True
            if held:
                state['hold_kept'] = True
                state['played_during_hold'] = False
        elif event == 'gen1':
            if state['active_generation'] is None:
                state['active_generation'] = 'gen1'
        elif event == 'gen2':
            if state['active_generation'] == 'gen1':
                state['gen1_replaced'] = True
            state['active_generation'] = 'gen2'
        elif event == 'permit_gen':
            state['gen_permission'] = 'permit_gen'
        elif event == 'permit_audio':
            state['audio_permission'] = 'permit_audio'
    return state


def strip_question_prefix(text):
    return re.sub(r'^\s*(?:новый\s+)?вопрос\s*[:—-]?\s*', '', text, flags=re.I).strip()


# --- the conversation map (CL2, ruling 3) ----------------------------------------------------------------------------------------
# Every history entry (one per answered question) also says how the listener lived it: ``at`` (the engine clock when the answer was
# published), ``chunks`` (the portions as dictated), ``spoken`` (how many of them the listener confirmed) and ``status``. The state
# points at the entry of the answer it holds (``entry``: its index in the history).
TURN_ROWS_KEPT = 128         # R09-3: the idempotency rows of `turns` (a retransmit is of the last few turns)
HISTORY_CHAR_BUDGET = 24_000   # R09-2: characters of the history the model is given (questions, answers, sources)
HISTORY_LIMIT = 20          # entries kept in the state
CHUNKED_ENTRIES = 5         # the newest entries keep their portions; older ones keep question, answer, status, spoken and at
MAP_TEXT_CHARS = 300        # each text of a conversation_map row
STATUSES = ('active', 'complete', 'interrupted', 'paused', 'revised')
_MAP_KEYS = frozenset({'at', 'chunks', 'spoken', 'status'})
_CORRECTION_OPENING = re.compile(r'^\W*поправка\b', re.I)     # answer policy v2: «Был неправ — начни с «Поправка:»»


def model_history(history):
    """The history the model is given, and the one the answer-reuse key covers: questions and answers (and their provenance),
    never the map's bookkeeping, which changes while the answer is dictated."""
    return [{key: value for key, value in entry.items() if key not in _MAP_KEYS}
            for entry in history or () if isinstance(entry, dict)]


def _entry_at(state):
    """The history entry of the answer ``state`` holds (or held last), whatever its status; else ``None``."""
    if not isinstance(state, dict):
        return None
    index, history = state.get('entry'), state.get('history')
    if type(index) is not int or not isinstance(history, list) or not 0 <= index < len(history):
        return None
    return history[index] if isinstance(history[index], dict) else None


def _current_entry(state):
    """The entry of the answer that is being dictated or is paused; ``None`` once it is over (or for a state from before the map)."""
    entry = _entry_at(state)
    return entry if entry is not None and entry.get('status') in ('active', 'paused') else None


def _sync_entry(state):
    """Write the listener's progress through the answer of ``state`` into its entry: confirmed portions and active / paused /
    complete. A restored answer (ruling 4c) holds only the unspoken part of its entry: ``spoken_base`` portions were said before.
    ROW-E35.1: a 'interrupted' status set by ``halt_plan`` (a job rejection) is never overwritten."""
    entry = _current_entry(state)
    if entry is None or not state.get('chunks') or state.get('pending_turn'):
        return
    if entry.get('status') == 'interrupted':
        return
    base = state['spoken_base'] if type(state.get('spoken_base')) is int else 0
    if state.get('completed'):
        chunks = entry.get('chunks')
        entry['spoken'] = len(chunks) if isinstance(chunks, list) else base + len(state['chunks'])
        entry['status'] = 'complete'
    else:
        issued = 1 if (state.get('issued_at') is not None and state['chunk_index'] == 0) else 0
        calculated = base + state['chunk_index'] + issued + (1 if state.get('stream_waiting_next') else 0)
        entry['spoken'] = max(entry.get('spoken', 0), calculated) if base == 0 else calculated
        entry['status'] = 'paused' if state.get('paused') else 'active'


def _close_entry(state, status=None):
    """The answer of ``state`` stops being current (a new question, a correction, a retire): its entry keeps how far the listener got,
    and is 'interrupted' while something is left unsaid, else 'complete' (``status`` overrides). Returns the entry, or ``None``."""
    entry = _current_entry(state)
    if entry is None:
        return None
    _sync_entry(state)
    chunks = entry.get('chunks') if isinstance(entry.get('chunks'), list) else []
    spoken = entry.get('spoken') if type(entry.get('spoken')) is int else 0
    entry['status'] = status or ('interrupted' if spoken < len(chunks) else 'complete')
    return entry


def _bound(history):
    """At most HISTORY_LIMIT entries; only the newest CHUNKED_ENTRIES keep their portions."""
    del history[:-HISTORY_LIMIT]
    while len(history) > 2 and sum(len(json.dumps(model_history([entry])[0], ensure_ascii=False)) for entry in history if isinstance(entry, dict)) > HISTORY_CHAR_BUDGET:
        del history[0]       # R09-2: the model reads what the history holds: a budget of characters beside the count, the two newest entries always stay
    for entry in history[:-CHUNKED_ENTRIES]:
        if isinstance(entry, dict):
            entry.pop('chunks', None)


def _split(entry):
    """``(said, unsaid)``: the text of the portions the listener confirmed and of the rest. An entry that no longer keeps its
    portions is split only when it was said to the end."""
    chunks = entry.get('chunks')
    if isinstance(chunks, list) and all(isinstance(chunk, str) for chunk in chunks):
        spoken = entry.get('spoken') if type(entry.get('spoken')) is int else 0
        spoken = max(0, min(spoken, len(chunks)))
        return ' '.join(chunks[:spoken]), ' '.join(chunks[spoken:])
    answer = entry.get('answer') if isinstance(entry.get('answer'), str) else ''
    return (answer, '') if entry.get('status') == 'complete' else ('', '')


def _head(text, limit):
    """The beginning of ``text``, at most ``limit`` characters (a cut one ends with «…»)."""
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def _tail(text, limit):
    """The end of ``text``, at most ``limit`` characters (a cut one begins with «…»)."""
    return text if len(text) <= limit else '…' + text[len(text) - limit + 1:].lstrip()


def unfinished(entry):
    """``{question, spoken_text, unspoken_text}`` of an entry that has something left unsaid, else ``None`` (texts uncapped)."""
    if not isinstance(entry, dict):
        return None
    said, unsaid = _split(entry)
    if not unsaid:
        return None
    question = entry.get('question') if isinstance(entry.get('question'), str) else ''
    return {'question': question, 'spoken_text': said, 'unspoken_text': unsaid}


# T03 (w2-t-check): a compound question names its parts each with its own preposition: «Расскажи про НДС, про УСН и про патент». A part is open while no content word of it was said.
_PART_PREPOSITIONS = ('про', 'о', 'об', 'обо')
_PART_SPLIT = re.compile(r'\s*(?:,|;|\s(?:и|а также)\s)\s*(?=(?:%s)\s)' % '|'.join(_PART_PREPOSITIONS), re.IGNORECASE)
_PART_LEADS = frozenset(stems(list(_PART_PREPOSITIONS)))


def _parts(question):
    """T03: the parts of a compound question («про X, про Y и про Z»), each with its preposition; [] for a question with fewer than two."""
    found = re.search(r'(?:^|\s)(?:%s)\s' % '|'.join(_PART_PREPOSITIONS), question or '', re.IGNORECASE)
    if not found:
        return []
    parts = [part.strip(' .?!') for part in _PART_SPLIT.split(question[found.start():].strip())]
    return parts if len(parts) > 1 and all(len(norm_words(part)) > 1 for part in parts) else []


def conversation_map(state, *, now, limit=3, window_s=600):
    """The recent part of the conversation as the listener lived it, oldest first: for each answered question published at most
    ``window_s`` seconds before ``now`` (the newest ``limit`` of them) its question, status, what was said and what was not. Each
    text is at most MAP_TEXT_CHARS characters: of what was said the end is kept, of the rest and of the question the beginning."""
    history = state.get('history') if isinstance(state, dict) else None
    rows = []
    for entry in history if isinstance(history, list) else ():
        if not isinstance(entry, dict) or entry.get('status') not in STATUSES:
            continue
        at = entry.get('at')
        if type(at) not in (int, float) or not 0 <= now - at <= window_s:
            continue
        said, unsaid = _split(entry)
        question = entry.get('question') if isinstance(entry.get('question'), str) else ''
        rows.append({'question': _head(question, MAP_TEXT_CHARS), 'status': entry['status'],
                     'spoken_text': _tail(said, MAP_TEXT_CHARS), 'unspoken_text': _head(unsaid, MAP_TEXT_CHARS)})
        parts = _parts(question)
        if parts:
            rows[-1]['open_parts'] = [part for part in parts if not (set(stems(norm_words(part))) - _PART_LEADS) & set(stems(norm_words(said)))]     # T03: the parts of a compound question the listener has not heard yet
        else:      # c22 (w9-map, N133): a compound question without a preposition per part («сколько стоит и когда привезут»)
            from .question_map import QuestionMap
            qm = QuestionMap()
            eid = qm.ask(question, at)
            qm.feed(eid, said)
            if len(qm.parts(eid)) > 1:
                rows[-1]['open_parts'] = [part['text'] for part in qm.open_parts(eid)]
    return rows[-limit:] if limit > 0 else []


# --- going on: NEXT and RESUME (CL2, ruling 4 + amendment A) ------------------------------------------------------------------------
# A try at the waiting portion (a part of it, a sloppy repeat): after one, «продолжай» moves on (QUESTION-T-06). The state remembers the
# position of the last try as ``attempt_at`` = [revision, chunk index]; a portion that is spoken anew forgets it (``_issue``).
ATTEMPT_REASONS = frozenset({'attempt_ru_alignment', 'attempt_shared_stem', 'attempt_repeat_cover'})
_RETURN_FORMS = frozenset({'resume_return', 'resume_return_first'})
# Keys that belong to the answer being dictated, not to the entry a restored answer comes from.
_TRANSIENT = ('streaming', 'stream_waiting_next', 'stream_turn_id', 'paused', 'answer_reuse_key', 'answer_created_at', 'replay_last',
              'attempt_at', 'previous_entry', 'repair_clarification', 'sources', 'retrieval_status', 'retrieved_at', 'spoken_base',
              'abandoned')


RESUME_NEXT_DAY_S = 36 * 3600      # U14-S8: how far back an explicit «продолжай» reaches; no other utterance gets it


def resume_window(cfg, decision):
    """The seconds an unfinished answer can still be resumed by ``decision``: ``resume_window_s``, or, for an explicit RESUME command, ``RESUME_NEXT_DAY_S``."""
    window = cfg['resume_window_s']
    if decision is not None and decision.kind == RESUME:
        return max(window, RESUME_NEXT_DAY_S)
    return window


def _waits(state):
    """Is there an answer whose portion waits for the listener (being dictated or paused)?"""
    return isinstance(state, dict) and not state.get('completed') and not state.get('pending_turn') and bool(state.get('chunks'))


def _unfinished_entries(state, now, window_s):
    """Indices of the entries an answer can be resumed from, oldest first: interrupted or paused, their portions kept, something left
    unsaid, published (or last resumed) at most ``window_s`` seconds before ``now``. The phone's session id is one constant for every
    call, so the window is what keeps yesterday's answers out (QUESTION-T-B12)."""
    found = []
    history = state.get('history') if isinstance(state, dict) else None
    for index, entry in enumerate(history if isinstance(history, list) else ()):
        if not isinstance(entry, dict) or entry.get('status') not in ('interrupted', 'paused'):
            continue
        chunks, spoken, at = entry.get('chunks'), entry.get('spoken'), entry.get('at')
        if not isinstance(chunks, list) or not all(isinstance(chunk, str) for chunk in chunks):
            continue
        if type(spoken) is not int or not 0 <= spoken < len(chunks) or type(at) not in (int, float) or not 0 <= now - at <= window_s:
            continue
        found.append(index)
    return found


def _topic_stems(text):
    words = norm_words(text) if isinstance(text, str) else list(text or ())
    return set(stems(word for word in words if (len(word) >= 3 or word.isdigit()) and word not in STOPWORDS))


def going_on(state, decision, *, now, window_s):
    """What an utterance that asks to go on does with ``state`` (CL2, ruling 4 + amendment A), as ``(plan, entry index)``:

    * ``'next'``     one portion forward, the next one spoken (NEXT while a portion waits; «продолжай» after a try at that portion);
    * ``'reissue'``  the waiting portion again (ruling 4a: the interlocutor's «продолжайте» helps, never cancels; 4b: a paused portion
      was cut, so even «дальше» says it again);
    * ``'restore'``  nothing waits (or a return form names an earlier answer): the unspoken portions of that entry become the plan (4c);
    * ``'question'`` nothing to go on with: the words as said go to the model (4d); with no answer at all yet it is ``'quiet'``;
    * ``'quiet'``    nothing is done (an answer is being made).
    A «вернёмся к <тема>» topic change (``decision.reason == 'topic_change'``) is a return when the topic shares a content stem with the
    question of a fresh unfinished entry (4e): ``'restore'`` (or ``'reissue'`` when it is the answer that waits). ``(None, None)``: the
    decision is not about going on and stays what it is. Pure: the engine and ControlledMedia decide alike."""
    if decision.kind not in (NEXT, RESUME):
        if decision.kind == REPEAT and isinstance(state, dict) and not _waits(state) and not state.get('pending_turn'):
            # c8b: the answer the listener left without a word (ControlledMedia abandoned its waiting portion): «повтори» says it again
            index = state.get('abandoned')
            if type(index) is int and index in _unfinished_entries(state, now, window_s):
                return 'restore', index
            return None, None
        if decision.reason != 'topic_change' or not isinstance(state, dict):
            return None, None
        topic = return_topic(norm_words(decision.question or ''))
        mine = _topic_stems(topic) if topic else set()
        if not mine:
            return None, None
        current = state.get('entry') if _current_entry(state) is not None else None
        for index in reversed(_unfinished_entries(state, now, window_s)):
            if index != current and mine & _topic_stems(state['history'][index].get('question')):
                return 'restore', index
        if current is not None and _waits(state) and mine & _topic_stems(state.get('question')):
            return 'reissue', None
        return None, None
    if not isinstance(state, dict) or state.get('pending_turn'):
        return 'quiet', None
    current = state.get('entry') if _current_entry(state) is not None else None
    candidates = [index for index in _unfinished_entries(state, now, window_s) if index != current]
    target = (candidates[0] if decision.reason == 'resume_return_first' else candidates[-1]) if candidates else None
    if _waits(state):
        if decision.reason in _RETURN_FORMS and target is not None:
            return 'restore', target
        if state.get('paused'):
            return 'reissue', None
        tried = state.get('attempt_at') == [state['revision'], state['chunk_index']]
        if decision.kind == NEXT or (decision.reason == 'resume_continue' and tried):
            if target is not None and not state.get('streaming') and state['chunk_index'] + 1 >= len(state['chunks']):
                return 'restore', target          # U140: the last portion of the answer to a question from the hall: «дальше» goes back to the story it interrupted
            return 'next', None
        return 'reissue', None
    if target is not None:
        # ROW-E35.1 / H6.2: a stale plan (age >= 30 s, a newer answer, or the
        # listener no longer on it) stays halted until an explicit «продолжай».
        # An explicit RESUME («продолжай») always restores.
        if decision.kind != RESUME:
            entry = state['history'][target]
            age = now - (entry.get('at') or 0)
            newer = state.get('entry') != target and state.get('entry') is not None
            on_plan = state.get('entry') == target
            if not _plan_stands(age, newer, on_plan):
                return 'quiet', None
        return 'restore', target
    return ('question', None) if state.get('history') else ('quiet', None)


PLAN_MAX_AGE_S = 30.0


def _plan_stands(plan_age_s, newer_answer_exists, listener_on_plan):
    """ROW-E35.1 / rule H6.2: an interrupted or rejected plan stays halted until an explicit «продолжай».

    An old plan may return on its own only when ALL three hold: the chunk age is
    strictly under 30 s, no newer answer has arrived since, and the listener was
    actively positioned on the plan. A job rejection or a halt leaves the plan
    stopped (``listener_on_plan`` False); a timestamp difference of 30 s or more,
    or a newer answer, rejects resumption outright."""
    if plan_age_s >= PLAN_MAX_AGE_S:
        return False
    if newer_answer_exists:
        return False
    if not listener_on_plan:
        return False
    return True


def _restore(state, index, revision, now):
    """Ruling 4c: the entry ``index`` (interrupted or paused, something unsaid) is the answer again, from its first unconfirmed portion:
    a new revision whose portions are the unspoken ones, cursor 0. The entry says so ('active', ``at`` = now: it was just resumed), and
    ``spoken_base`` keeps how many of its portions were said before (``_sync_entry``)."""
    entry = state['history'][index]
    spoken = entry['spoken']
    rest = list(entry['chunks'][spoken:])
    for key in _TRANSIENT:
        state.pop(key, None)
    for key in ('sources', 'retrieval_status', 'retrieved_at'):
        if key in entry:
            state[key] = entry[key]
    state.update(revision=revision, question=entry.get('question') or '', answer=entry.get('answer') or ' '.join(rest), chunks=rest,
                 chunk_index=0, completed=False, pending_turn=None, entry=index, spoken_base=spoken)
    entry.update(status='active', at=now)


def _damage(state):
    """Why a stored session state cannot be used (a short token), or ``None`` when it can.

    The phone's session id is one constant for every call, so a row that cannot be read must never be read again: it would fail
    every later call (DEF-T-07). Checked: the shape every turn relies on, not the optional extras (those are checked where used)."""
    if not isinstance(state, dict):
        return 'not_an_object'
    if type(state.get('revision')) is not int:
        return 'revision'
    chunks = state.get('chunks')
    if not isinstance(chunks, list) or not all(isinstance(chunk, str) for chunk in chunks):
        return 'chunks'
    index = state.get('chunk_index')
    if type(index) is not int or not 0 <= index <= len(chunks):
        return 'chunk_index'
    if type(state.get('completed')) is not bool:
        return 'completed'
    if not state['completed'] and not state.get('pending_turn') and index >= len(chunks):
        return 'chunk_index'
    pending = state.get('pending_turn')
    if pending is not None and not isinstance(pending, str):
        return 'pending_turn'
    if not isinstance(state.get('answer'), str) or not isinstance(state.get('question', ''), str):
        return 'text'
    history = state.get('history')
    if not isinstance(history, list) or not all(
            isinstance(entry, dict) and isinstance(entry.get('question', ''), str) and isinstance(entry.get('answer', ''), str)
            for entry in history):
        return 'history'
    return None


class PublicationRefused(ValueError):
    """Wave G: this material cannot be published (see ``EchoEngine._produce``). Not a failure of the turn."""


КАРТА_ПРОБЛЕМ = {}


def load_plan(chat):
    return {"hour": 0, "chat": chat, "rows": []}


def match_classes(plan, karta, fuzzy=True):
    repeats = []
    texts = [row.get("text", "") for row in plan.get("rows", [])]
    for cls, entry in karta.items():
        variants = [entry.get("old_error", "")] + entry.get("variants", [])
        for text in texts:
            for variant in variants:
                if variant and variant in text:
                    repeats.append(cls)
                    break
            else:
                continue
            break
    return repeats


def scan_all_classes(karta, classes):
    return list(classes)


def decide_speedup(progress, repeats):
    if not repeats:
        return "нет"
    return "быстрее"


def write_tick(rec):
    pass


def on_tick(hour):
    plan = load_plan("chat-1")
    repeats = match_classes(plan, КАРТА_ПРОБЛЕМ, fuzzy=True)
    proposal = decide_speedup(None, repeats)
    import time
    rec = {
        "progress": None,
        "repeated_classes": repeats,
        "repeats": repeats,
        "proposal": proposal,
        "checked_classes": scan_all_classes(КАРТА_ПРОБЛЕМ, ("R37", "R38", "R39")),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if not repeats:
        rec["note"] = "повторов нет"
        rec["repeat_found"] = False
    else:
        rec["repeat_found"] = True
    write_tick(rec)
    return rec


class EchoEngine:
    def __init__(self, path='', generate=None, *, context='', qa=None, settings=None, clock=None):
        self.path = Path(path) if path else None
        self.generate = generate
        self.context = context
        self.qa = qa or []
        self.settings = settings  # any subset of the keys of settings.DEFAULTS; may be replaced at any time
        self.clock = clock or time.time
        self._generation_lock = threading.Lock()
        self._active_generations = {}
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._db() as db:
                db.execute('CREATE TABLE IF NOT EXISTS sessions (session_id TEXT PRIMARY KEY, state TEXT NOT NULL)')
                # A stored state that cannot be read is moved here (the latest one per session), never read again (DEF-T-07).
                db.execute('CREATE TABLE IF NOT EXISTS damaged_sessions (session_id TEXT PRIMARY KEY, state BLOB, reason TEXT, set_aside_at REAL)')
                db.execute('CREATE TABLE IF NOT EXISTS turns (session_id TEXT, turn_id TEXT, reply TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0, issued_index INTEGER, PRIMARY KEY(session_id,turn_id))')
                columns = {row[1] for row in db.execute('PRAGMA table_info(turns)')}
                if 'revision' not in columns:
                    db.execute('ALTER TABLE turns ADD COLUMN revision INTEGER NOT NULL DEFAULT 0')
                if 'issued_index' not in columns:
                    db.execute('ALTER TABLE turns ADD COLUMN issued_index INTEGER')
                if 'outcome' not in columns:
                    db.execute('ALTER TABLE turns ADD COLUMN outcome TEXT')      # see EchoEngine.publication

    @contextmanager
    def _db(self):
        db = sqlite3.connect(str(self.path), timeout=150)
        db.execute('PRAGMA busy_timeout=150000')
        try:
            with db:
                yield db
        finally:
            db.close()

    def _update_generation_tracking(self, session_id, revision, cancellation_event, invalidate_previous):
        """Apply generation-token changes only after the owning SQLite claim commits."""
        if cancellation_event is None and not invalidate_previous:
            return
        with self._generation_lock:
            active = self._active_generations.get(session_id)
            if invalidate_previous and active and active[0] <= revision:
                active[1].set()
                self._active_generations.pop(session_id, None)
                active = None
            if cancellation_event is not None:
                # A higher revision may have committed and registered while this
                # caller was leaving its transaction. Never replace its token.
                if active and active[0] >= revision:
                    cancellation_event.set()
                else:
                    if active:
                        active[1].set()
                    self._active_generations[session_id] = (revision, cancellation_event)

    def _read_state(self, db, session_id):
        """The stored state of ``session_id``, or ``None``. A row that cannot be used (``_damage``) is moved aside in the same
        transaction with ONE warning (a reason token, never a word of the conversation), and the session starts clean. A database
        without the ``sessions`` table (a fresh test database) is no stored state either."""
        try:
            row = db.execute('SELECT state FROM sessions WHERE session_id=?', (session_id,)).fetchone()
        except Exception:
            return None
        if not row:
            return None
        try:
            state = json.loads(row[0])
            reason = _damage(state)
        except (TypeError, ValueError, RecursionError):
            state, reason = None, 'unreadable'
        if reason is None:
            return state
        db.execute('INSERT OR REPLACE INTO damaged_sessions VALUES (?,?,?,?)', (session_id, row[0], reason, self.clock()))
        db.execute('DELETE FROM sessions WHERE session_id=?', (session_id,))
        logger.warning('echo-sync state damaged: the stored session was set aside and starts clean reason=%s', reason)
        return None

    def _generation_is_current(self, session_id, revision, turn_id):
        """Check the durable claim so a superseded stream cannot continue across instances."""
        with self._db() as db:
            latest = self._read_state(db, session_id)
        return bool(latest and latest.get('revision') == revision and latest.get('pending_turn') == turn_id)

    def replay_e091_gaps(self, path):
        """ROW-E08.3.r1: replay the R1-R4 event stream from ``path`` and return the reply state dict (see module ``replay_e091_gaps``)."""
        return replay_e091_gaps(path)

    def state(self, session_id):
        with self._db() as db:
            return self._read_state(db, session_id)

    def find_ruflo_scale_module(self, keys):
        """ROW-U208.1: look for a ready three-role scale (two raisers, one lowerer, judge) in the ruflo package.

        Scans the repository/package for modules whose text matches the scale keys
        (``queen``, ``worker``, ``vote``, ``scale``, ``FLAW-B``, ``median``, ``RED``,
        ``потолок 60``) and whose signature is exactly two raising roles, one lowering
        role, a judge/median, a −5 penalty for FLAW-B and a 60 cap under RED. Returns
        the module name string when found, else ``None``. Prefers what is ready in
        ruflo; never writes a scheme of its own.
        """
        import importlib.util
        import os
        import re

        root = os.getcwd()
        candidates = []
        for dirpath, dirnames, filenames in os.walk(root):
            if any(part.startswith('.') or part == '__pycache__' for part in dirpath.split(os.sep)):
                dirnames[:] = []
                continue
            for name in filenames:
                if not name.endswith('.py'):
                    continue
                path = os.path.join(dirpath, name)
                try:
                    with open(path, encoding='utf-8', errors='ignore') as fh:
                        text = fh.read()
                except OSError:
                    continue
                if not all(re.search(r'\b%s\b' % re.escape(k), text) for k in keys if k not in ('потолок 60',)) \
                        and 'потолок 60' not in text:
                    continue
                candidates.append(os.path.relpath(path, root))

        def _matches(module_text):
            raisers = len(re.findall(r'\b(?:queen|worker|raise|повышатель)\b', module_text))
            lowerers = len(re.findall(r'\b(?:lower|понижатель)\b', module_text))
            has_judge = bool(re.search(r'\b(?:judge|vote|медиана|median)\b', module_text))
            has_flaw = 'FLAW-B' in module_text and re.search(r'-5|минус\s*5', module_text)
            has_cap = 'RED' in module_text and re.search(r'потолок\s*60|cap\s*60|60', module_text)
            return raisers >= 2 and lowerers >= 1 and has_judge and has_flaw and has_cap

        for rel in candidates:
            try:
                with open(os.path.join(root, rel), encoding='utf-8', errors='ignore') as fh:
                    text = fh.read()
            except OSError:
                continue
            if _matches(text):
                return rel
        return None

    def record_decision(self, row, verdict, checked, log_path):
        """ROW-U208.1: append a timestamped decision row for ``row`` to the JSON log at ``log_path``."""
        import json
        import time
        from pathlib import Path

        path = Path(log_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime('%Y-%m-%dT%H:%M:%S')
        if verdict and verdict != 'в ruflo отсутствует':
            verdict = f'есть в ruflo: {verdict}'
        line = json.dumps({'row': row, 'at': stamp, 'verdict': verdict, 'checked': list(checked)},
                          ensure_ascii=False)
        with open(path, 'a', encoding='utf-8') as fh:
            fh.write(line + '\n')

    @staticmethod
    def current(state):
        """The portion a silence timer may speak again; SILENT when there is none (a paused answer has none: ruling 1)."""
        if not state:
            return SILENT
        if state.get('completed') or state.get('pending_turn') or state.get('stream_waiting_next') or state.get('paused'):
            return SILENT
        return state['chunks'][state['chunk_index']]

    @staticmethod
    def _issue(state, cfg, now, *, replay_waiting=False):
        """Speak the current portion. Remember when (echo guard); with ``inline_repeat`` say it twice. A portion that is spoken ends
        a pause: the dictation goes on."""
        if state:
            state.pop('repair_clarification', None)
        if not state or state.get('completed') or state.get('pending_turn'):
            return SILENT
        if state.get('stream_waiting_next') and not replay_waiting:
            return SILENT
        state.pop('paused', None)
        state.pop('attempt_at', None)          # the portion is said anew: a try at it is still to come
        portion = state['chunks'][state['chunk_index']]
        twice = cfg['inline_repeat']
        state['issued_at'] = now
        state['issued_syl'] = syllables(portion) * (2 if twice else 1)
        return f'{portion}{INLINE_GAP}{portion}' if twice else portion

    @staticmethod
    def _pause(state):
        """The listener's «стоп» (ruling 1): keep the plan - the portions and the cursor - and say nothing until they ask for it.

        Coordinator ruling (W1F-B, 3 Nov 2026): the pause keeps the CURRENT answer whole. A stream that is still open stays open: what the
        producer still says of this answer joins the plan (``extend_answer``, ``revise``) and is never spoken while paused - it is spoken
        from the paused portion on «продолжай / ещё раз / повтори» or a resume. The controller bounds such a stream (its post-publication
        cap, ControlledMedia._stalled_stream) and the cursor waits at the frontier meanwhile. Only a new question discards the old answer's
        tail (``retire``). A closed stream whose frontier had already been confirmed was said to the end: the answer is over, not paused.
        A stopped answer is not offered again as the reusable answer to the same question either (a listener who stops it and asks again
        wants a fresh one)."""
        for key in ('answer_reuse_key', 'answer_created_at'):
            state.pop(key, None)
        if state.get('streaming'):
            state['paused'] = True
            return
        for key in ('stream_waiting_next', 'stream_turn_id'):
            state.pop(key, None)
        if not state['completed']:
            state['paused'] = True

    @staticmethod
    def _next(state, cfg, now):
        """Amendment A: one portion forward without a repeat (the listener's explicit «дальше»). The ACK path, frontier rules included, but
        without the echo guard: the word is not the portion, and our own voice never says it. Returns ``(reply, reason)``."""
        if state.get('stream_waiting_next'):
            return SILENT, 'stream_frontier_already_consumed'
        if state.get('streaming') and state['chunk_index'] + 1 >= len(state['chunks']):
            state['stream_waiting_next'] = True
            return SILENT, 'stream_frontier_waiting_for_text'
        state['chunk_index'] += 1
        state['completed'] = state['chunk_index'] >= len(state['chunks'])
        return EchoEngine._issue(state, cfg, now), 'one_portion_forward'

    @staticmethod
    def _too_early(state, cfg, now):
        """(elapsed, needed) seconds when a "repeat" arrives sooner than our own voice could have been spoken."""
        if not cfg['echo_guard']:
            return None
        issued, syl = state.get('issued_at'), state.get('issued_syl')
        if not isinstance(issued, (int, float)) or not isinstance(syl, (int, float)):
            return None  # a state written before the guard existed has no baseline
        elapsed, needed = now - issued, syl * cfg['sec_per_syllable']
        return (elapsed, needed) if 0 <= elapsed < needed else None

    @staticmethod
    def _log(session_id, turn_id, kind, reason, state, text):
        # Keep the call signature for existing callers, but never format the
        # transcript or conversational identifiers into ordinary diagnostics.
        logger.info('echo-sync decision kind=%s reason=%s revision=%s index=%s',
                    kind, reason, state.get('revision') if state else None,
                    state.get('chunk_index') if state else None)

    def publication(self, session_id, turn_id):
        """Wave G: what became of the answer of ``turn_id``. ``'pending'``: it is being made. ``'published'``: its portions are the plan.
        ``'refused'``: the material was not publishable (an unverified text, nothing to portion): nothing is planned and the turn stays open -
        the same turn id tries again with what it has then, on the same revision, while nothing newer has taken over (``_reclaim_refused``).
        ``'failed'``: a technical failure: the turn is over. ``None``: no answer was made for this turn (no row, not a question, a row older
        than this column)."""
        with self._db() as db:
            row = db.execute('SELECT outcome,revision FROM turns WHERE session_id=? AND turn_id=?', (session_id, turn_id)).fetchone()
            latest = self._read_state(db, session_id) if row else None
        if row and row[0] is None and latest and latest.get('pending_turn') == turn_id and latest.get('revision') == row[1]:
            return 'pending'
        return row[0] if row else None

    def _reclaim_refused(self, session_id, turn_id):
        """Wave G: a turn whose publication was refused (``publication``) tries again: the same claim - same turn id, same revision, nothing
        retired or cancelled by it - while nothing newer holds the session. The tuple of ``_claim_question`` to produce it, else None."""
        with self._db() as db:
            if not db.execute("SELECT 1 FROM turns WHERE session_id=? AND turn_id=? AND outcome='refused'", (session_id, turn_id)).fetchone():
                return None
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT revision FROM turns WHERE session_id=? AND turn_id=? AND outcome='refused'", (session_id, turn_id)).fetchone()
            state = self._read_state(db, session_id)
            if not row or not state or state.get('revision') != row[0] or state.get('pending_turn') or state.get('chunks'):
                return None
            state['pending_turn'] = turn_id
            db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(state, ensure_ascii=False), session_id))
            db.execute('UPDATE turns SET outcome=NULL WHERE session_id=? AND turn_id=?', (session_id, turn_id))
        self._log(session_id, turn_id, 'publication', 'refused_turn_tries_again', state, '')
        return row[0], state['question'], model_history(state['history']), None, None

    def reply(self, *, session_id, turn_id, text, request, model, decided, going=None, basis=None, settings=None, asked=None):
        """Carries out the verdict ``decided`` on ``text``: the engine reads no text for the KIND of an utterance (B, КАРТА_РЕШЕНИЙ §8: one owner of the kind; the judge of the
        controller, or ``utterance_judge.plain_ruling`` for a host with none).

        ``decided``: the verdict (``Decision``: kind, reason; for a question or a correction also the question, which is ``text`` when it names none). ``going``: ``(plan, target)``
        of ``going_on`` for a NEXT or a RESUME (the owner worked it out; None: nothing to go on with). ``basis``: ``(revision, index or None)`` of the state the verdict was made on;
        a verdict made on another revision or another portion is not carried out (QUIET, ``stale_ruling``).

        ``asked``: the whole utterance when ``text`` is only the part of it that was judged (``ControlledMedia._early_tail``: what the listener
        said after a portion the stable partial had already confirmed decides the KIND, but the question is everything they said). Where the
        verdict is a question or a correction, that is what is recorded as the question; for every other verdict, and for a prepared answer,
        it is ignored."""
        text = str(text or '').strip()
        cfg = resolve(settings if settings is not None else self.settings)
        claim = self._reclaim_refused(session_id, turn_id)
        if claim is not None:
            return self._produce(session_id, turn_id, claim, cfg, request, model)
        pending = None
        cancellation_event = None
        invalidate_previous = False
        with self._db() as db:
            # Claim/invalidate in a short transaction. Never hold a SQLite writer
            # while the private provider request is running.
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            revision = state['revision'] if state else 0
            cached = db.execute('SELECT reply,revision,issued_index FROM turns WHERE session_id=? AND turn_id=?', (session_id, turn_id)).fetchone()
            if cached:
                if state is None and cached[1] == 0 and cached[0] == READY_REPLY:
                    return READY_REPLY
                current = (state and not state.get('completed') and not state.get('pending_turn')
                           and cached[1] == revision and cached[2] == state['chunk_index'])
                if cached[0] != SILENT and current:
                    # Re-delivery can speak again. Guard its actual cached text, even
                    # if inline_repeat settings changed since the original request.
                    state['issued_at'] = self.clock()
                    state['issued_syl'] = syllables(cached[0])
                    state['repair_clarification'] = cached[0] == REPAIR_PROMPT
                    db.execute('UPDATE sessions SET state=? WHERE session_id=?',
                               (json.dumps(state, ensure_ascii=False), session_id))
                    reply = cached[0]
                else:
                    # Old positions (including legacy cache rows without a cursor)
                    # must not replay stale audio after progress or reconnect.
                    reply = SILENT
                self._log(session_id, turn_id, 'cached', 'same_turn_retry' if current else 'obsolete_turn_retry', state, text)
                return reply
            decision = decided
            now = self.clock()
            plan, target = going if going is not None else (None, None)
            stale = basis is not None and (state is None or basis[0] != state['revision'] or (basis[1] is not None and basis[1] != state['chunk_index']))
            if decision.kind in (QUESTION, CORRECTION) and decision.prepared is None:
                question = str(asked).strip() if asked else decision.question or text
                decision = decision._replace(question=question)
            kind, reason = decision.kind, decision.reason
            if stale:
                kind, reason, plan = QUIET, 'stale_ruling', None       # the verdict is of another state than the one that stands now: nothing is carried out
            reply = SILENT
            if kind == GREETING:
                reply = READY_REPLY
            elif kind == ACK:
                early = self._too_early(state, cfg, now)
                if early:
                    # Our own voice heard back, not the user: neither advance nor speak.
                    kind, reason = QUIET, 'echo_guard: heard back after %.2fs, a repeat needs %.2fs' % early
                elif state.get('stream_waiting_next'):
                    # This portion was already accepted while its continuation
                    # was being produced. A second spoken ACK cannot advance.
                    reason = 'stream_frontier_ack_already_consumed'
                elif state.get('streaming') and state['chunk_index']+1 >= len(state['chunks']):
                    state['stream_waiting_next'] = True
                    reason = 'stream_frontier_waiting_for_text'
                else:
                    state['chunk_index'] += 1
                    state['completed'] = state['chunk_index'] >= len(state['chunks'])
                    reply = self._issue(state, cfg, now)
            elif kind == REPEAT and state and state.get('completed') and state.get('chunks') and not state.get('pending_turn'):
                # «Повтори» after the last portion (scenarios sc06/sc09 were silent): that portion once more; the cursor and the
                # completion stay, and the cue is authorized only while this answer is the current one (see ControlledMedia.authorized).
                reply = state['chunks'][-1]
                state['issued_at'] = now
                state['issued_syl'] = syllables(reply)
                state['replay_last'] = state['revision']
                reason = 'repeat_of_the_last_portion'
            elif kind in (REPEAT, REPLAY):
                if state and state.get('paused') and kind == REPLAY and reason not in EXPLICIT_REPLAYS:
                    # A pause ends on a request, not on a stray try at the paused portion or a word that shares its stem.
                    reason = 'paused_' + reason
                else:
                    reply = self._issue(state, cfg, now, replay_waiting=True)
            elif kind in (NEXT, RESUME):
                # CL2, ruling 4 + amendment A (see going_on). No model call in any of these branches.
                if plan == 'next':
                    reply, done = self._next(state, cfg, now)
                elif plan == 'reissue':
                    reply, done = self._issue(state, cfg, now, replay_waiting=True), 'the_portion_again'
                elif plan == 'restore':
                    revision += 1
                    invalidate_previous = True          # whatever was playing or queued of the answer it replaces is stale
                    _close_entry(state)
                    _restore(state, target, revision, now)
                    reply, done = self._issue(state, cfg, now), 'unfinished_answer_restored'
                else:
                    done = 'nothing_to_go_on_with'
                reason = f'{reason}:{done}'
            elif kind == CLARIFY_REPAIR:
                # No content generation, no cursor/revision change. If echo
                # guarding is enabled its baseline must be the actual prompt.
                reply = REPAIR_PROMPT
                # A rejected answer must never become eligible again when a
                # later ACK/REPEAT clears the transient clarification flag.
                state.pop('answer_reuse_key', None)
                state.pop('answer_created_at', None)
                state['repair_clarification'] = True
                state['issued_at'] = now
                state['issued_syl'] = syllables(reply)
            elif kind == STOP:
                if state:
                    # A new revision: every cached reply and queued cue of what was playing is stale (the sound is cut at once).
                    revision += 1
                    invalidate_previous = True
                    state['revision'] = revision
                    if state.get('pending_turn'):
                        # Nothing of the answer exists yet, so there is no plan to keep: the answer being made is cancelled.
                        state.update(answer='', chunks=[], chunk_index=0, completed=True, pending_turn=None)
                        for key in ('sources','retrieval_status','retrieved_at','streaming','stream_waiting_next','stream_turn_id'):
                            state.pop(key,None)
                    elif not state.get('completed') and state.get('chunks'):
                        self._pause(state)
                        reason = 'stop_pauses_the_answer' if state.get('paused') else 'stop_after_the_whole_answer'
            elif kind in (QUESTION, CORRECTION):
                # The existing durable answer can service a literal consecutive
                # stable definition. Never reuse contextual or verified facts.
                reused = False
                if kind == QUESTION and decision.prepared is None and state and state.get('answer') and not state.get('pending_turn'):
                    created = state.get('answer_created_at')
                    if type(created) in (int, float) and 0 <= now-created <= 300:
                        try:
                            context = self.context() if callable(self.context) else self.context
                            seen = model_history(state['history'])
                            key = answer_key(decision.question, seen, context, model, request,
                                             verification_required=needs_verification(decision.question, seen))
                            reused = bool(key and key == state.get('answer_reuse_key'))
                        except Exception:
                            reused = False
                if reused:
                    revision += 1
                    invalidate_previous = True
                    state.update(revision=revision, chunks=portions(state['answer'],cfg),
                                 chunk_index=0, completed=False, pending_turn=None)
                    state.pop('spoken_base', None)
                    entry = _entry_at(state)
                    if entry is not None:
                        # The same answer is dictated again from its first portion: its entry is the current one again.
                        entry.update(at=now, chunks=list(state['chunks']), spoken=0, status='active')
                    reply = self._issue(state,cfg,now)
                    reason = 'stable_definition_reuse'
                else:
                    pending, state, revision, cancellation_event = self._claim_question(
                        state, revision, decision, kind, turn_id)
                    invalidate_previous = True
            if kind in (REPLAY, QUIET) and reason in ATTEMPT_REASONS and _waits(state):
                state['attempt_at'] = [state['revision'], state['chunk_index']]     # CL2: a try at this portion (see going_on)
            if state:
                _sync_entry(state)
                db.execute('INSERT OR REPLACE INTO sessions VALUES (?,?)', (session_id, json.dumps(state, ensure_ascii=False)))
            db.execute('INSERT INTO turns (session_id,turn_id,reply,revision,issued_index) VALUES (?,?,?,?,?)',
                       (session_id, turn_id, reply, revision, state['chunk_index'] if state else None))
            db.execute('DELETE FROM turns WHERE session_id=? AND rowid NOT IN (SELECT rowid FROM turns WHERE session_id=? ORDER BY rowid DESC LIMIT ?)', (session_id, session_id, TURN_ROWS_KEPT))     # R09-3
        self._update_generation_tracking(session_id, revision, cancellation_event, invalidate_previous)
        self._log(session_id, turn_id, kind, reason, state, text)
        if pending is None:
            return reply
        return self._produce(session_id, turn_id, pending, cfg, request, model)

    def _produce(self, session_id, turn_id, pending, cfg, request, model):
        """Make the answer of a claimed turn and publish it. Wave G, the publication contract: what is refused here is the MATERIAL
        (``PublicationRefused``), not the turn: the turn stays open for a text that may pass (``publication``); only a technical failure ends it."""
        claimed_revision, question, history, prepared, cancellation_event = pending
        answer, parts, provenance, reusable, context = '', [], {}, False, None
        stream_answer = False
        stream_final = True
        refused = False
        try:
            context = self.context() if callable(self.context) else self.context
            if prepared:
                generated = prepared['answer']
            elif hasattr(self.generate, 'generate_cancellable'):
                generated = self.generate.generate_cancellable(
                    question, history, context, request, model,
                    cancellation_event=cancellation_event,
                    is_current=lambda: self._generation_is_current(session_id, claimed_revision, turn_id),
                )
            else:
                generated = self.generate(question, history, context, request, model)
            stream_answer = isinstance(generated,StreamingAnswer)
            stream_final = generated.final if stream_answer else True
            # c8: an answer from memory after a lookup with no source ('unsourced') is taken: «Не нашёл» is for a model that gives nothing. Whether the
            # model opened with «По памяти» changes nothing the listener hears (the cue never carries it), and refusing a plain wording was 30 s of silence
            # (w3_01, c12). What stays refused without the hedge is a number the question does not have: a rate, a sum or a date is never made up.
            # Wave G: the local reference base holds checked official texts: it needs no lookup.
            raw_answer=getattr(generated,'raw_text',str(generated))
            if stream_answer and needs_verification(question,history) and generated.retrieval_status!='local_reference' and not (
                    generated.sources and generated.retrieval_status=='source_backed') and not (
                    generated.retrieval_status=='unsourced' and (hedged(raw_answer,question) or not says_a_number(str(generated),question))):
                raise PublicationRefused('Unverified answer cannot publish a streaming prefix')
            if isinstance(generated,SourcedAnswer):
                provenance = {'sources':list(generated.sources),'retrieval_status':generated.retrieval_status,
                              'retrieved_at':generated.retrieved_at}
            else:
                reusable = True        # its reuse key is made at the publication, over the history as it is stored then
            answer = str(generated).strip()
            parts = portions(answer, cfg)
            first_chunk=getattr(generated,'first_chunk',None) if stream_answer else None
            if first_chunk is not None:
                parts=None
                if not isinstance(first_chunk,str) or not first_chunk.strip() or not answer.startswith(first_chunk):
                    raise PublicationRefused('Invalid immutable first chunk')
                rest=answer[len(first_chunk):]
                if rest and first_chunk[-1].isalnum() and rest[0].isalnum():
                    raise PublicationRefused('First chunk cuts a word')
                parts=[first_chunk]+self._portions_after([first_chunk],answer[len(first_chunk):],cfg)
            if not parts:
                # A text the controller hands over may still grow; the answer of a model request is all there will be.
                raise PublicationRefused('Empty answer') if stream_answer else ValueError('Empty answer')
        except PublicationRefused as refusal:
            refused, parts = True, []
            logger.info('echo-sync decision kind=publication reason=refused detail=%s revision=%s', str(refusal).replace(' ', '_'), claimed_revision)
        except Exception as failure:
            # DEF-FAULT-09: the cause is named by its CLASS only - a message may carry the question or the answer (decision logs hold no conversation)
            logger.warning('Echo private answer could not be generated; outdated sequence remains stopped reason=%s', type(failure).__name__)
        finally:
            if cancellation_event is not None:
                with self._generation_lock:
                    active = self._active_generations.get(session_id)
                    if active and active[1] is cancellation_event:
                        self._active_generations.pop(session_id, None)
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            latest = self._read_state(db, session_id)
            if not latest or latest['revision'] != claimed_revision or latest.get('pending_turn') != turn_id:
                # A newer question/stop has already won: discard all late text.
                return SILENT
            latest['pending_turn'] = None
            previous = latest.get('previous_entry') if refused else latest.pop('previous_entry', None)
            if parts:
                now = self.clock()
                latest.update(answer=answer, chunks=parts, chunk_index=0, completed=False)
                if stream_answer:
                    latest.update(streaming=not stream_final, stream_waiting_next=False, stream_turn_id=turn_id)
                latest.update(provenance)
                stored = latest['history']
                if _CORRECTION_OPENING.match(answer) and type(previous) is int and 0 <= previous < len(stored):
                    stored[previous]['status'] = 'revised'       # «Поправка: …» replaces the answer before it
                stored.append({'question':question, 'answer':answer, **provenance,
                               'at':now, 'chunks':list(parts), 'spoken':0, 'status':'active'})
                if stream_answer and not stream_final:
                    stored[-1]['incomplete'] = True
                _bound(stored)
                latest['entry'] = len(stored) - 1
                if reusable:
                    # Over the history the model saw, as it is stored from now on (bounded), so that a literal repeat finds it.
                    prior = model_history(stored[:-1])
                    reuse_key = answer_key(question, prior, context, model, request,
                                           verification_required=needs_verification(question, prior))
                    if reuse_key:
                        latest.update(answer_reuse_key=reuse_key, answer_created_at=now)
                reply = self._issue(latest, cfg, now)
            else:
                reply = SILENT
            db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(latest, ensure_ascii=False), session_id))
            db.execute('UPDATE turns SET reply=?,issued_index=?,outcome=? WHERE session_id=? AND turn_id=? AND revision=?',
                       (reply, latest['chunk_index'] if parts else None, 'published' if parts else 'refused' if refused else 'failed',
                        session_id, turn_id, claimed_revision))
            return reply

    def halt_plan(self, session_id):
        """ROW-E35.1 / H6.2: a job rejection halts the plan. The latest history entry is marked 'interrupted'
        (the plan was stopped, not completed) so the record shows the halt."""
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            if not state:
                return
            history = state.get('history')
            if isinstance(history, list) and history:
                entry = history[-1]
                if isinstance(entry, dict):
                    entry['status'] = 'interrupted'
                    db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(state, ensure_ascii=False), session_id))

    def retire(self, session_id, reason='superseded'):
        """The caller has moved on (a new question was accepted, an early question was withdrawn): the answer of the session stops
        being current. This is NOT the listener's «стоп» (that pauses, ruling 1) and no text is classified here.

        The state is cleared exactly as a stop used to clear it - a new revision (every cached reply and cue of the old one is stale),
        no portions, no provenance, no stream, the running generation cancelled - and the history entry keeps how far the listener
        got ('interrupted' while something is left unsaid, else 'complete'). Returns ``{question, spoken_text, unspoken_text}`` of
        the answer when something was left unsaid, else ``None``. ``reason`` is a token for the log."""
        closed = None
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            if not state:
                return None
            entry = _close_entry(state)
            if entry is not None and entry.get('status') == 'interrupted':
                closed = unfinished(entry)
            revision = state['revision'] + 1
            state.update(revision=revision, answer='', chunks=[], chunk_index=0, completed=True, pending_turn=None)
            for key in ('sources', 'retrieval_status', 'retrieved_at', 'streaming', 'stream_waiting_next', 'stream_turn_id',
                        'spoken_base', 'attempt_at', 'abandoned'):
                state.pop(key, None)
            if reason == 'abandoned' and entry is not None and entry.get('status') == 'interrupted' and type(state.get('entry')) is int:
                state['abandoned'] = state['entry']      # c8b: «повтори» may bring it back (going_on)
            db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(state, ensure_ascii=False), session_id))
        self._update_generation_tracking(session_id, revision, None, True)
        self._log(session_id, None, 'retire', str(reason), state, '')
        return closed

    def resume_entry(self, session_id, index, explicit=False):
        """G3: the answer of history entry ``index``, which a newer answer took over, is the answer again (the restore of «продолжай», ruling 4c, without the
        words): what is current now is closed as a new question closes it, a new revision, the entry's unspoken portions, cursor 0. Returns the portion that
        waits, or None when the entry cannot be resumed (``_unfinished_entries``). ``explicit``: the listener said «продолжай» (U14-S8: the long window of the next day)."""
        cfg = resolve(self.settings)
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            now = self.clock()
            if not state or index not in _unfinished_entries(state, now, max(cfg['resume_window_s'], RESUME_NEXT_DAY_S) if explicit else cfg['resume_window_s']):
                return None
            revision = state['revision'] + 1
            _close_entry(state)
            _restore(state, index, revision, now)
            reply = self._issue(state, cfg, now)
            _sync_entry(state)
            db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(state, ensure_ascii=False), session_id))
        self._update_generation_tracking(session_id, revision, None, True)
        self._log(session_id, None, 'resume', 'suspended_answer_resumed', state, '')
        return reply

    def revised(self, session_id, question, answer):
        """H2 rule 4: a repair of the text channel took the place of this answer (the text of a repair need not open with «Поправка»): its entry says 'revised', as after «Поправка: …»,
        and no «продолжай» or take-back finds it again. True when it was found."""
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            for entry in reversed((state or {}).get('history') or ()):
                if isinstance(entry, dict) and entry.get('question') == question and entry.get('answer') == answer:
                    entry['status'] = 'revised'
                    db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(state, ensure_ascii=False), session_id))
                    self._log(session_id, None, 'answer', 'answer_revised', state, '')
                    return True
        return False

    def rewind(self, *, session_id, revision, index, waiting=False):
        """Take back the one step an acknowledgement has just made (``ControlledMedia._early_tail``: the stable partial confirmed the portion at
        ``index``, and the rest of the same utterance turns out to ask for that portion again, so the listener has not moved on). ``waiting``:
        whether the frontier of a stream was already waiting for text before that acknowledgement.

        True when the state is again what it was before that step: the cursor on ``index``, the dictation not completed, the frontier flag as it
        was. That includes an acknowledgement that changed nothing (an echo, a portion already consumed at the frontier). False, and nothing
        changed, when the state is not where that acknowledgement left it: another revision, a question in flight, the cursor gone further than
        one step, a portion that is not there. Nothing is spoken: the caller asks for the repeat the usual way."""
        if type(index) is not int or type(revision) is not int:
            return False
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            if not state or state.get('revision') != revision or state.get('pending_turn'):
                return False
            here, parked = state.get('chunk_index'), bool(state.get('stream_waiting_next'))
            if here == index and parked == bool(waiting) and not state.get('completed'):
                return True
            # One portion on (past the last one: completed), unless the frontier waited before the acknowledgement (it consumed nothing then: the
            # stream moved the cursor by itself) or waits now (a second acknowledgement has been made since); or the frontier now waits for text
            # (``waiting`` is False here: had it been True, the state would be the one above and nothing would be left to take back).
            stepped = here == index + 1 and not parked and not waiting
            frontier = here == index and parked
            if not (stepped or frontier) or not 0 <= index < len(state.get('chunks') or ()):
                return False
            state['chunk_index'], state['completed'] = index, False
            if 'stream_waiting_next' in state:
                state['stream_waiting_next'] = False
            _sync_entry(state)
            db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(state, ensure_ascii=False), session_id))
            return True

    def extend_answer(self, *, session_id, revision, answer, final=False):
        """Append an immutable producer-confirmed prefix to the active stream.

        None rejects a stale/rewritten/closed stream. SILENT accepts an update
        with no new playback authority. A returned cue is authorized exactly
        once when an ACK had already reached the old frontier. This method
        neither calls a model nor changes an already planned portion.
        """
        if type(revision) is not int or not isinstance(answer,str) or type(final) is not bool:
            return None
        cfg = resolve(self.settings)
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            if not state or state.get('revision')!=revision or not state.get('stream_turn_id') or state.get('pending_turn'):
                return None
            previous = state['answer']
            if not state.get('streaming'):
                return SILENT if final and answer==previous else None
            if not answer.startswith(previous):
                return None
            tail = answer[len(previous):]
            if previous and tail and previous[-1].isalnum() and tail[0].isalnum():
                return None
            # A decimal continuation would change a protected already-issued
            # number even though it starts with punctuation rather than a letter.
            if previous[-1:].isdigit() and re.match(r'^[.,]\d',tail):
                return None
            added = self._portions_after(state['chunks'],tail,cfg)
            state['answer'] = answer
            state['chunks'].extend(added)
            reply = SILENT
            if state.get('stream_waiting_next') and added:
                state['chunk_index'] += 1
                state['stream_waiting_next'] = False
                if not state.get('paused'):                 # a paused answer is never spoken: its next portion waits for the resume
                    reply = self._issue(state,cfg,self.clock())
            if final:
                state['streaming'] = False
                if state.get('stream_waiting_next'):
                    state['stream_waiting_next'] = False
                    state['chunk_index'] += 1
                    state['completed'] = True
            history = state['history'][-1]
            history['answer'] = answer
            if final:
                history.pop('incomplete',None)
            entry = _current_entry(state)
            if entry is not None:
                entry['chunks'] = list(state['chunks'])     # the portions as dictated, the extensions included
            _sync_entry(state)
            db.execute('UPDATE sessions SET state=? WHERE session_id=?',(json.dumps(state,ensure_ascii=False),session_id))
            return reply

    @staticmethod
    def _portions_after(chunks, tail, cfg):
        """The portions of ``tail``, the text that follows the last stored chunk.

        A tail is portioned on its own, so one that is exactly a phrase the phone handles itself («Хватит.», «Пока.») has
        no portion at all, and its words would be lost without a trace. Such a tail leads with the last words of the
        previous chunk instead: the listener hears a word again, never a phrase it must not repeat.

        The text of a stream is already spoken text: the producer (ControlledMedia) expanded the abbreviations once, for the
        whole answer, so a fragment is not expanded again (DEF-SEG-14: «ВВП» would be spelled out in every fragment), yet a
        term that stands in it is still never cut."""
        added = portions(tail,cfg,spoken=True)
        if added or not WORDS.search(tail or ''):
            return added
        return EchoEngine._with_overlap(chunks,tail,cfg)

    @staticmethod
    def _with_overlap(chunks, tail, cfg):
        words = chunks[-1].split() if chunks else []
        tail = str(tail)
        joint = '' if tail[:1].isspace() or tail[:1] in '.,;:!?…' else ' '   # «остановиться» + «. Хватит.» stays «остановиться. Хватит.»
        for size in range(1, len(words)+1):
            added = portions(' '.join(words[-size:])+joint+tail,cfg,spoken=True)
            if added:
                return added
        # Nothing to lead the phrase with that is not itself chatter (the previous chunk is only fillers: «Да!» + «Хватит.» is a phone
        # phrase for every overlap size): the previous chunk and the tail are ONE unit, so that the words of the answer are never dropped
        # without a trace. With no previous chunk at all a lone phone phrase is chatter and adds nothing.
        if words and WORDS.search(tail):
            return [' '.join((' '.join(words)+joint+tail).split())]
        return []

    def revise(self, *, session_id, revision, keep, tail, final=False, settings=None):
        """Replace what the listener has not confirmed of the active stream (Task E3c, audit M04).

        The producer's text no longer continues what was published: the cloud started its answer again after the listener's repeat,
        or rewrote it. The first ``keep`` portions stay exactly as they are and the portions of ``tail`` follow them; ``keep`` may never
        be smaller than the number of portions the listener has confirmed (those are said and stay said). The stored answer becomes the
        kept portions joined by spaces, then ``tail``: later ``extend_answer`` calls continue THAT text.

        When the portion the listener is on (heard, not confirmed) is replaced, its cue is stale: the answer gets a new revision and the
        new portion in its place is the reply. At the stream frontier (the listener confirmed everything and waits) the first new portion
        is the reply. Otherwise nothing is spoken now. Returns ``(reply, revision, answer)``; None when the state is not the open stream
        this revision was made for, or when the listener would be left with no portion at all.

        Like ``extend_answer`` (INTEG7, CL2 x E3c): the state is read with ``_read_state`` (a damaged row is set aside), a stream that is
        closed takes no revision (a correction or the end of the answer was final; CL2's quiet notes go up only then), and the history entry
        of the answer follows - its portions as they will be dictated, ``spoken`` and the status (CL2's conversation map): a revised answer
        that is interrupted and resumed goes on with the revised text, never with what the cloud withdrew."""
        if type(revision) is not int or type(keep) is not int or not isinstance(tail, str) or type(final) is not bool:
            return None
        cfg = resolve(self.settings if settings is None else settings)     # ``settings``: the tail is cut by them (w2-portion)
        tail = tail.strip()
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._read_state(db, session_id)
            if (not state or state.get('revision') != revision or not state.get('stream_turn_id') or not state.get('streaming')
                    or state.get('pending_turn') or state.get('completed')):
                return None
            chunks, index, waiting = state['chunks'], state['chunk_index'], bool(state.get('stream_waiting_next'))
            confirmed = index + 1 if waiting else index
            if not confirmed <= keep <= len(chunks):
                return None
            kept = chunks[:keep]
            added = self._portions_after(kept, tail, cfg) if tail else []
            if not kept and not added:
                return None
            head = ' '.join(kept)
            answer = head + (' ' if head and tail else '') + tail
            now, reply = self.clock(), SILENT
            state.update(chunks=kept + added, answer=answer, streaming=not final)
            if not waiting and keep == index:
                # The portion the listener heard last is not the portion any more: its cue (and any cached reply) is stale.
                state['revision'] = revision + 1
                if added:
                    reply = SILENT if state.get('paused') else self._issue(state, cfg, now)     # never spoken while paused
                elif final:
                    state['completed'] = True
                else:
                    state['chunk_index'], state['stream_waiting_next'] = index - 1, True   # index >= 1: ``kept`` is not empty
            elif waiting:
                if added:
                    state['chunk_index'], state['stream_waiting_next'] = index + 1, False
                    reply = SILENT if state.get('paused') else self._issue(state, cfg, now)
                elif final:
                    state['chunk_index'], state['stream_waiting_next'], state['completed'] = index + 1, False, True
            history = state['history'][-1]
            history['answer'] = answer
            if final:
                history.pop('incomplete', None)
            else:
                history['incomplete'] = True
            entry = _current_entry(state)
            if entry is not None:
                entry['chunks'] = list(state['chunks'])     # the portions as dictated: the revised ones
            _sync_entry(state)
            db.execute('UPDATE sessions SET state=? WHERE session_id=?', (json.dumps(state, ensure_ascii=False), session_id))
            return reply, state['revision'], answer

    def adapt_rest(self, *, session_id, revision, level):
        """w2-portion: cut the portions NOT YET SAID again at the length of ``level`` (portioner.ADAPT_LEVELS); None when nothing changed.

        Kept: every portion up to and including the one the listener is on (confirmed or heard); the text of the rest is unchanged (``revise`` with
        the level's settings), so words and numbers stay, the cursor and the revision stay. Never while paused or on a closed / not streamed answer."""
        if type(revision) is not int or type(level) is not int or resolve(self.settings)['portion_adapt'] != 'on':
            return None
        with self._db() as db:
            state = self._read_state(db, session_id)
        if (not state or state.get('revision') != revision or state.get('paused') or not state.get('streaming')
                or state.get('pending_turn') or state.get('completed')):
            return None
        keep = state['chunk_index'] + 1
        rest = ' '.join(state['chunks'][keep:])
        if not rest:
            return None
        got = self.revise(session_id=session_id, revision=revision, keep=keep, tail=rest, settings=level_settings(self.settings, level))
        if got is None or got[0] != SILENT:
            return got
        return got if self.state(session_id)['chunks'] != state['chunks'] else None

    @staticmethod
    def _claim_question(state, revision, decision, kind, turn_id):
        previous = None
        if state:
            # The answer being dictated stops being current; its entry is the «previous answer» a «Поправка» would revise.
            _close_entry(state)
            previous = state.get('entry') if type(state.get('entry')) is int else state.get('previous_entry')
        history = list(state['history']) if state else []
        if kind == CORRECTION and state.get('pending_turn') and state.get('question'):
            history.append({'question': state['question'], 'answer': '', 'incomplete': True})
        revision += 1
        state = {'schema':2, 'revision':revision, 'question':decision.question, 'answer':'',
                 'chunks':[], 'chunk_index':0, 'completed':True,
                 'pending_turn':turn_id, 'history':history}
        if type(previous) is int:
            state['previous_entry'] = previous
        cancellation_event = threading.Event() if decision.prepared is None else None
        pending = (revision, decision.question, model_history(history), decision.prepared, cancellation_event)
        return pending, state, revision, cancellation_event
