"""U14 conversation ledger (memory core). Pure: no clock of its own beyond ``at``, no I/O, not wired to anything yet.
Who writes what: the provider writes the listener's final words (``user_final``, with the ``final_rev`` U15 ``Resolutions`` hands out), the engine writes answers, the X-CUE source writes what was played
(``play_began`` / ``play_done`` / ``play_cut``). The ledger has no identity rules of its own: it drops only an exact (tid, final_rev) duplicate; a newer final_rev of the same tid replaces the older text.
What was heard of a cut portion: ``heard_s = clamp(cut - began - PLAY_LAG_S, 0, voiced_s)``, turned into words by syllables."""
import datetime
import json
import logging
import re
import time
from collections import deque, namedtuple
from pathlib import Path

from .textutil import WORDS, syllables

LEDGER_HOT = 6000            # records kept in memory
PLAY_LAG_S = 0.35            # estimate: from the cue's start to the first sound at the listener's ear (to be replaced by SAPI marks)
LEDGER_DAY_BYTES = 8_000_000  # one day file stops growing here (memory goes on)
LEDGER_KEEP_DAYS = 14        # day files older than this are removed (only files that match the name pattern)
SYLLABLE_S = 0.19            # fallback pace when the voiced length is unknown
LEDGER_CARRY_S = 36 * 3600   # U14-S8: how far back the recap of earlier calls reaches
RECAP_CHARS = 600            # U14-S8: the recap is never longer than this
CONVERSATION_GAP_S = 600.0   # M1-e2, «стартовое»: a call opened at most this long after the newest record goes on with the conversation (a dropped line, a redial after a silence)

logger = logging.getLogger('echo-sync')
_DAY_FILE = re.compile(r'^ledger-(\d{4}-\d{2}-\d{2})\.jsonl$')

Rec = namedtuple('Rec', 'kind tid text at final_rev echo ref superseded wall who', defaults=(None, False, None, False, None, None))
USER, CLOUD, ANSWER, PLAY = 'user', 'cloud', 'answer', 'play'
BACK = 'back'      # M1-g: ``who`` of a listener's final that is the prompt said aloud (the judge's ack): our words in the owner's voice, not the room's. None: the room
_SENTENCE_END = '.!?…'


def _words(text):
    return [m.group() for m in WORDS.finditer(str(text or ''))]


def _clip(text, n):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= n else text[:n - 1].rstrip() + '…'


def _heard_count(words, fraction):
    """How many leading words lie fully inside the first ``fraction`` of the syllables."""
    sylls = [max(1, syllables(w)) for w in words]
    budget = sum(sylls) * max(0.0, min(1.0, fraction)) + 1e-9
    used = n = 0
    for s in sylls:
        if used + s > budget:
            break
        used += s
        n += 1
    return n


class ConversationLedger:
    def __init__(self, hot=LEDGER_HOT, lag_s=PLAY_LAG_S, directory=None, wall=time.time, keep_days=LEDGER_KEEP_DAYS, day_bytes=LEDGER_DAY_BYTES, since_on_wall=False):
        """``since_on_wall``: the start of a call the readers are given (``recap``, ``v6_memory.Projection``) is on the ledger's ``wall`` clock (the controller's ``call_began`` is the
        engine's clock, and the controller gives the ledger that clock as ``wall``), not on the clock of the records' ``at`` (``on_records`` turns one into the other). Off: ``since`` is on ``at``."""
        self._dir = Path(directory) if directory else None
        self._wall = wall
        self._since_wall = bool(since_on_wall)
        self._opened = None          # (at, wall) of the last ``open_call``: the two clocks read at one moment
        self._last_before = self._began = None      # M1-e2: the newest record's wall time when the last call opened; the start of the conversation (``conversation``)
        self._day_bytes = day_bytes
        self._disk_ok = self._dir is not None
        self._capped = set()         # day files that reached the cap
        self._replaying = False
        self._recap_key = self._recap_text = None   # U14-S10
        self._rw = None              # the wall time of the line being replayed
        self._open_w = None          # the wall time this call was opened (None: no call opened here)
        self._hot, self._recs, self._nconv, self._nplay = hot, deque(), 0, 0      # U89c: ``hot`` counts the conversation rows only; the playback rows have a quarter of it besides
        self._evicted = 0            # records that fell off the left end (absolute position = index + this)
        self._latest = {}            # (kind, key) -> absolute position of the newest record: a revision finds its predecessor without a scan
        self._seen = set()           # (tid, final_rev) already written
        self._plays = {}             # cue -> dict(words, began, voiced_s, end, heard_n)
        self._lag = lag_s
        if self._disk_ok:
            self._prune(keep_days)
            if self._disk_ok:
                self._load(hot)

    # --- disk tier: one JSONL file per day, append-only; a failure turns the disk off once and memory goes on ---
    def _fail(self, why):
        if self._disk_ok:
            self._disk_ok = False
            logger.warning('conversation ledger: disk off, memory only (%s)', why)

    def _prune(self, keep_days):
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            wall_date = datetime.date.fromtimestamp(self._wall())
            file_dates = [datetime.date.fromisoformat(m.group(1)) for f in self._dir.iterdir() if (m := _DAY_FILE.match(f.name))]
            base_date = max(file_dates) if file_dates else wall_date   # the ledger's own newest day file is its present: a wall clock ahead of the ledger (the engine's clock not yet set on a redial) must not prune the ledger's own recent days
            edge = base_date - datetime.timedelta(days=keep_days)
            for f in self._dir.iterdir():
                m = _DAY_FILE.match(f.name)
                if m and datetime.date.fromisoformat(m.group(1)) < edge:
                    f.unlink()
        except (OSError, ValueError) as e:
            self._fail(e)

    def _load(self, hot):
        """The tail of the newest day files, oldest first, replayed through the ordinary methods."""
        try:
            files = sorted((f for f in self._dir.iterdir() if _DAY_FILE.match(f.name)), key=lambda f: f.name)
            lines = []
            for f in reversed(files):
                lines = f.read_text(encoding='utf-8', errors='replace').splitlines() + lines
                if len(lines) >= hot:
                    break
        except OSError as e:
            self._fail(e)
            return
        self._replaying = True
        try:
            for line in lines[-hot:]:
                try:
                    self._replay(json.loads(line))
                except (ValueError, KeyError, TypeError):
                    continue            # a torn or foreign line is skipped
        finally:
            self._replaying = False

    def _replay(self, d):
        k = d['k']
        self._rw = d.get('w')
        if k == USER:
            self.user_final(d['tid'], d['text'], final_rev=d['rev'], echo=d.get('echo', False), at=d['at'], who=d.get('who'))
        elif k == ANSWER:
            self.answer(d['aid'], d['text'], tid=d.get('tid'), supersedes=d.get('sup'), at=d['at'])
        elif k == PLAY:
            self.play_began(d['cue'], d['text'], d['at'], d.get('voiced'))
        elif k == 'end':
            self._end(d['cue'], d['how'], d['at'])
        elif k == 'who':
            self._mark(d['tid'], d['rev'], d.get('who'))

    def _stamp(self):
        return self._rw if self._replaying else self._wall()

    def _write(self, d):
        if not self._disk_ok or self._replaying:
            return
        d = dict(d, w=self._wall())
        name = 'ledger-%s.jsonl' % time.strftime('%Y-%m-%d', time.localtime(self._wall()))
        if name in self._capped:
            return
        path = self._dir / name
        try:
            line = json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n'
            if path.exists() and path.stat().st_size + len(line.encode('utf-8')) > self._day_bytes:
                self._capped.add(name)
                logger.warning('conversation ledger: %s reached the day cap, memory only for the rest of the day', name)
                return
            with open(path, 'a', encoding='utf-8') as fh:
                fh.write(line)
        except OSError as e:
            self._fail(e)

    def _add(self, rec, key=None):
        self._recs.append(rec)
        if rec.kind == PLAY:
            self._nplay += 1
            if self._nplay > self._hot // 4:      # U89c: the cues have a quarter of the room beside the conversation rows (a long call speaks thousands, only the last ones are read): the oldest quarter of them goes, from wherever it stands (a rare compaction)
                cut, kept = self._nplay // 4, deque()
                for r in self._recs:
                    if r.kind == PLAY and cut > 0:
                        cut -= 1
                        self._plays.pop(r.ref, None)
                    else:
                        kept.append(r)
                self._recs, self._evicted, self._nplay = kept, 0, sum(r.kind == PLAY for r in kept)
                self._latest = {(r.kind, r.ref if r.kind == ANSWER else r.tid): i for i, r in enumerate(kept) if r.kind != PLAY}      # the positions of the newest records of a key, made again
        else:
            self._nconv += 1
            while self._nconv > self._hot:      # the oldest conversation row goes, with whatever cues stand before it
                gone = self._recs.popleft()
                self._evicted += 1
                if gone.kind == PLAY:
                    self._nplay -= 1
                    self._plays.pop(gone.ref, None)
                else:
                    self._nconv -= 1
        if key is not None:
            self._latest[key] = self._evicted + len(self._recs) - 1
        return rec

    def _supersede(self, key, same=None):
        """Mark the newest record of ``key`` superseded; with ``same``: only when that record holds this question (``tid``)."""
        pos = self._latest.get(key)
        i = None if pos is None else pos - self._evicted
        if i is not None and 0 <= i < len(self._recs) and not self._recs[i].superseded and (same is None or self._recs[i].tid == same[0]):
            self._recs[i] = self._recs[i]._replace(superseded=True)

    def open_call(self, at):
        """A call begins (``begin_call``): a marker line for the day files; nothing in memory."""
        if not self._replaying:
            self._last_before = self._last_wall()
            self._open_w = self._wall()
            self._opened = (at, self._open_w)
        self._write({'k': 'call', 'at': at})

    def _last_wall(self):
        """The wall time of the newest record that has one (None: none)."""
        for r in reversed(self._recs):
            if r.wall is not None:
                return r.wall
        return None

    def conversation(self, began, gap_s):
        """M1-e2: the start of the conversation the readers count from (``since``, on the wall clock), at an ``open_call``. A call opened at most ``gap_s`` after the newest record the
        ledger holds goes on with the conversation it was serving (a dropped line, a redial: the words of 20 s ago are this conversation's); else it starts one at ``began``."""
        last = self._last_before
        if not (last is not None and self._open_w is not None and 0 <= self._open_w - last <= gap_s):
            self._began = began
        return self._began

    def use_wall(self, wall):
        """M1-e: a new owner of the ledger (the controller of a redial) gives its wall clock; the records already in it keep their stamps."""
        self._wall = wall

    def on_records(self, since):
        """M1-a: ``since`` (the start of the call) on the clock of the records' ``at``. One clock for the whole ledger: with ``since_on_wall`` it is a time of the ``wall`` clock, moved by the
        difference of the two clocks read together at the last ``open_call``; before any call was opened, the ``at`` of the first record stamped at or after it on the wall clock."""
        if since is None or not self._since_wall:
            return since
        if self._opened is not None:
            return since - self._opened[1] + self._opened[0]
        later = [r.at for r in self._recs if r.wall is not None and r.wall >= since]
        return min(later) if later else since

    # --- what the listener said ---
    def append(self, text, *, tid=None, at=0.0):
        """ROW-U14.3: record one spoken portion in the journal; returns the record."""
        tid = tid if tid is not None else str(self._evicted + len(self._recs))
        self._supersede((USER, tid))
        return self._add(Rec(USER, tid, str(text or ''), at, None, False, wall=self._stamp()), (USER, tid))

    def user_final(self, tid, text, *, final_rev, echo=False, at=0.0, who=None):
        """A final of what the microphone heard. ``who``: None, the room; ``BACK``, the prompt said aloud by the owner (M1-g)."""
        key = (tid, final_rev)
        if key in self._seen:
            self._mark(tid, final_rev, who)
            return None
        self._seen.add(key)
        self._supersede((USER, tid))
        line ={'k': USER, 'tid': tid, 'text': str(text or ''), 'rev': final_rev, 'echo': bool(echo), 'at': at}
        self._write(dict(line, who=who) if who else line)
        return self._add(Rec(USER, tid, str(text or ''), at, final_rev, bool(echo), wall=self._stamp(), who=who), (USER, tid))

    def _mark(self, tid, final_rev, who):
        """M1-g: the final is written as soon as it comes, the judge rules on it after: the same (tid, final_rev) again with another ``who`` changes only that."""
        pos = self._latest.get((USER, tid))
        i = None if pos is None else pos - self._evicted
        if i is None or not 0 <= i < len(self._recs) or self._recs[i].final_rev != final_rev or self._recs[i].who == who:
            return
        self._recs[i] = self._recs[i]._replace(who=who)
        self._write({'k': 'who', 'tid': tid, 'rev': final_rev, 'who': who})

    def cloud_text(self, tid, text, *, at=0.0):
        """An interim text of the cloud ear: kept for the trace, never counted as the listener's words."""
        self._supersede((CLOUD, tid))
        return self._add(Rec(CLOUD, tid, str(text or ''), at), (CLOUD, tid))

    # --- what the helper answered ---
    def answer(self, aid, text, *, tid=None, supersedes=None, at=0.0):
        """An answer row. ``supersedes``: the row of the revision before it; M1-b: it is marked superseded only when it answered the SAME question (``tid``): the answer to another
        question is the conversation, not an earlier version of this answer."""
        if supersedes is not None:
            self._supersede((ANSWER, supersedes), same=(tid,))
        self._write({'k': ANSWER, 'aid': aid, 'text': str(text or ''), 'tid': tid, 'sup': supersedes, 'at': at})
        return self._add(Rec(ANSWER, tid, str(text or ''), at, None, False, aid, wall=self._stamp()), (ANSWER, aid))

    # --- what was played (X-CUE) ---
    def play_began(self, cue, text, at, voiced_s=None):
        if cue in self._plays:
            return None
        words = _words(text)
        voiced = float(voiced_s) if voiced_s else max(1, sum(max(1, syllables(w)) for w in words)) * SYLLABLE_S
        self._plays[cue] = {'words': words, 'began': at, 'voiced_s': voiced, 'end': None, 'heard_n': 0}
        self._write({'k': PLAY, 'cue': cue, 'text': str(text or ''), 'at': at, 'voiced': voiced_s})
        return self._add(Rec(PLAY, None, str(text or ''), at, None, False, cue, wall=self._stamp()))

    def _end(self, cue, how, at):
        p = self._plays.get(cue)
        if p is None or p['end'] is not None:
            return None                      # a cue ends once
        p['end'] = how
        self._write({'k': 'end', 'cue': cue, 'how': how, 'at': at})
        if how == 'done':
            p['heard_n'] = len(p['words'])
        else:
            heard_s = max(0.0, min(p['voiced_s'], at - p['began'] - self._lag))
            p['heard_n'] = _heard_count(p['words'], heard_s / p['voiced_s'])
        return p['heard_n']

    def play_done(self, cue, at):
        return self._end(cue, 'done', at)

    def play_cut(self, cue, at):
        return self._end(cue, 'cut', at)

    def heard(self, cue):
        p = self._plays.get(cue)
        return list(p['words'][:p['heard_n']]) if p else []

    # --- reading ---
    def user_words(self, n, skip=None):
        """The last ``n`` words: walks back from the newest record and stops as soon as ``n`` words are in hand. ``skip``: a turn id left out (the command's own final)."""
        if n <= 0:
            return []
        out = []
        for r in reversed(self._recs):
            if r.kind == USER and not r.superseded and not r.echo and r.tid != skip:
                out = _words(r.text) + out
                if len(out) >= n:
                    break
        return out[-n:]

    def played_words(self, n):
        if n <= 0:
            return []
        out = []
        for r in reversed(self._recs):
            if r.kind == PLAY:
                out = self.heard(r.ref) + out
                if len(out) >= n:
                    break
        return out[-n:]

    def last_sentence(self, owner='user'):
        if owner == 'user':
            texts = [r.text for r in self._recs if r.kind == USER and not r.superseded and not r.echo]
        else:
            texts = [' '.join(self.heard(r.ref)) for r in self._recs if r.kind == PLAY and self.heard(r.ref)]
        if not texts:
            return ''
        text = texts[-1].strip()
        body = text.rstrip(_SENTENCE_END + ' ')
        cut = max((body.rfind(c) for c in _SENTENCE_END), default=-1)
        return text[cut + 1:].strip() if cut >= 0 else text

    def recap_calls(self, window_s=LEDGER_CARRY_S, chars=RECAP_CHARS):
        """U14-S8: a short, deterministic recap of the exchanges of EARLIER calls (before this call opened, not older than ``window_s`` by the wall clock), newest first, as many as ``chars`` hold:
        «N ч назад: «question» - the beginning of the answer». The pointer is the time and the question. Empty when nothing qualifies (a memory ledger knows no earlier call)."""
        now = self._wall()
        edge = self._open_w if self._open_w is not None else float('inf')
        asked = {r.tid: r for r in self._recs if r.kind == USER and not r.superseded and not r.echo}
        head, lines = 'Прошлые разговоры (кратко):', []
        used = len(head)
        for r in reversed(self._recs):
            q = asked.get(r.tid) if r.kind == ANSWER and not r.superseded else None
            if q is None or r.wall is None or not r.wall < edge or now - r.wall > window_s:
                continue
            ago = now - r.wall
            line = '- %s назад: «%s» - %s' % ('%d ч' % (ago // 3600) if ago >= 3600 else '%d мин' % (ago // 60), _clip(q.text, 80), _clip(r.text, 90))
            if used + 1 + len(line) > chars:
                break
            lines.append(line)
            used += 1 + len(line)
        return head + '\n' + '\n'.join(lines) if lines else ''

    def recap(self, since=None, exclude_last_exchanges=6, limit=8, chars=RECAP_CHARS):
        """U14-S10: the topic recap of THIS call for the model: the answered exchanges from ``since`` (the call's start) except the last ``exclude_last_exchanges`` (the model has those word for word),
        at most ``limit`` of them spread evenly from the first to the last, at most ``chars`` in all: «- 10 мин: «question» - the beginning of the answer». The pointer is the minute of the call and the question.
        It is kept until the count of older exchanges changes (an exchange left the window), so the prompt cache holds. Empty when nothing is older than the window."""
        since = self.on_records(since)
        asked ={r.tid: r for r in self._recs if r.kind == USER and not r.superseded and not r.echo}
        rows = []
        for r in self._recs:
            q = asked.get(r.tid) if r.kind == ANSWER and not r.superseded else None
            if q is not None and (since is None or q.at >= since):
                rows.append((q, r))
        older = rows[:max(0, len(rows) - max(0, exclude_last_exchanges))]
        if not older or limit <= 0:
            return ''
        key = (since, len(older), limit, chars, older[-1][1].ref)
        if self._recap_key == key:
            return self._recap_text
        n = min(limit, len(older))
        picked = [older[0]] if n == 1 else [older[i * (len(older) - 1) // (n - 1)] for i in range(n)]
        head = 'Ранее в этом разговоре:'
        room = max(20, (chars - len(head) - len(picked)) // len(picked))       # per line, newline included
        lines = []
        for q, a in picked:
            pre = '- %d мин: «' % ((q.at - (since or 0.0)) // 60)
            body = room - len(pre) - 4
            lines.append(pre + _clip(q.text, max(8, body * 6 // 10)) + '» - ' + _clip(a.text, max(4, body - body * 6 // 10)))
        self._recap_key, self._recap_text = key, (head + '\n' + '\n'.join(lines))[:chars]
        return self._recap_text

    topic_source = "v6_memory"

    @property
    def cursor(self):
        """ROW-U14.3: the absolute position of the newest record (the journal cursor)."""
        return self._evicted + len(self._recs) - 1 if self._recs else self._evicted

    def tail(self, n):
        """ROW-U14.3: the last ``n`` spoken portions from the journal (USER rows, not superseded, not echo), in spoken order."""
        if n <= 0:
            return []
        out = []
        for r in reversed(self._recs):
            if r.kind == USER and not r.superseded and not r.echo:
                out.append(r.text)
                if len(out) >= n:
                    break
        return list(reversed(out[-n:]))

    def decision(self):
        """ROW-U14.3: a stable decision value derived from the journal contents only (no per-process hash salting)."""
        return len(self._recs)

    def dump(self):
        """ROW-U14.3: serialise the journal (records + cursor) to a JSON string."""
        data = {
            'cursor': self.cursor,
            'recs': [r._asdict() for r in self._recs],
        }
        return json.dumps(data, ensure_ascii=False)

    @classmethod
    def load(cls, path):
        """ROW-U14.3: rebuild a ledger from a ``dump`` JSON file; the cursor is restored."""
        ledger = cls(directory=None)
        try:
            data = json.loads(Path(path).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return ledger
        for d in data.get('recs', []):
            ledger._recs.append(Rec(**{k: d.get(k) for k in Rec._fields}))
        return ledger

    def records(self):
        """V6 memory: a read-only copy of the records in memory, oldest first (a ``Rec`` is immutable). The projections of echo_sync/v6_memory.py are rebuilt from it."""
        return tuple(self._recs)

    def __len__(self):
        return len(self._recs)


def dialogue_continuation_cursor(ledger, text):
    """ROW-H31-07.1: 'продолжайте' resolves to the newest COMPLETED listener turn (final_rev True), never a stale uncompleted one."""
    if str(text or '').strip() != 'продолжайте':
        return ''
    for r in reversed(ledger._recs):
        if r.kind == USER and r.final_rev and not r.superseded and not r.echo:
            return r.text
    return ''


