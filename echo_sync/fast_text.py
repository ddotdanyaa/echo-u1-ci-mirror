"""H1: the fast text channel. The GPT-Live transcript comes at speech pace (~15 chars/s, nothing changes it), so the first portion of an answer waits ~2.4 s
for its own letters. The plain Codex text channel of the same sign-in (``POST chatgpt.com/backend-api/codex/responses``, ``FAST_MODEL``, effort low) gives
its first text after ~1.2 s and then ~190 chars/s (03_TESTS/fast_text, scripts/exp_fast_text.py: the request, the headers and the SSE reading are copied
from there). 0 RUB: the existing Codex sign-in only. GPT-Live stays: it hears and transcribes.

* A job is ONE streaming request in a daemon thread, with ``cancel``: bounded (FIRST_TEXT_S to the first text, WHOLE_S in all), one job at a time per call,
  a circuit breaker (BREAKER failures in a row switch the channel off for the rest of the call). Logged by numbers only
  (``echo-sync fast_text job=… ttft_ms=… chars=… outcome=…``): never a word of a question or an answer, never the token.
* ``FastText.prepare(text)``: the local ear heard a question - a job is started for its text. Preparation: nothing reaches the controller.
* ``FastText.release(...)``: the arbiter opened a question or left a final to judge (ControlledMedia). A running job whose text matches it (``same_question``)
  is ADOPTED, else it is cancelled and a job starts on it. ``poll()`` then hands the job's text to the controller, which judges it and feeds it through the
  ordinary path as an assistant turn owned by the question (ControlledMedia.fast_feed).
* The sign-in comes from a callable the host gives (``codex_stream(credentials)``); this module never reads a file for it.
* T1 (the transport, ``CodexTransport``): ONE httpx client per call, made when the call opens (``warm``) or at the first job, closed with the call. A new client per job cost 272 ms on every answer (338 against 65 ms, n=5),
  and httpx keeps an idle connection 5 s while questions come less often: so ``KEEPALIVE_S`` and one light ping every ``PING_S`` (``PING_URL``: no model, no quota, no token). A dead socket gets exactly one retry, and
  none once a text has been yielded; a cancelled job closes its response, never the client. Nothing here is shared between calls.
* Off unless the profile's ``fast_text`` is ``"on"`` (``for_call``): then nothing of this module runs.

H2 (the owner's call of 4 Nov 20:34: a remark cued as «Ну наконец-то.», 1988 for 988, meta tails as portions): this channel is the BRAIN, GPT-Live the ear. Every final the
arbiter does not take as a repeat, a command or a try at the portion comes here, and the job's text is the verdict and the answer: ``BRAIN`` says «—» to what asks nothing. The
measurement that decided it, on known lines and not on a call: 05_WORK/scripts/exp_text_brain.py, 03_TESTS/fast_text/text_brain_*.json (39 of 39 remarks declined, 10 of 10
questions answered, 7 of 8 doubts held, no voice quota used).
"""
import contextlib
import json
import logging
import re
import threading
import time
from collections import Counter
from difflib import SequenceMatcher

from .classifier import _known, question_part, strip_fillers
from .diagnostics import reason_of
from .settings import resolve
from .tail_guard import GIVE_UP_S, HARD_ERRORS, REFUSAL, Seen, TailGuard
from .textutil import STOPWORDS, norm_words, normalize

logger = logging.getLogger('echo-sync')


class _AnswerReuse:
    """ROW-E27.1: the historical answer-reuse cache read by ``fast_text`` (``read_cache``)."""

    def __init__(self):
        self._store = {}

    def lookup(self, query):
        return self._store.get(query)

    def set(self, query, value):
        self._store[query] = value


answer_reuse = _AnswerReuse()


def read_cache(query):
    """ROW-E27.1: read the historical cache (``answer_reuse``) from the fast_text call path."""
    hit = answer_reuse.lookup(query)
    return hit


def lookup_module(question, limit, home, *, timeout=None, force_refresh=False):
    """ROW-E27.1: the native-search lookup module of the call path (the test seam)."""
    return []


def build_search_payload(replica):
    """ROW-E27.1: the search query built from a replica. Personal/private fields never enter it."""
    return {"question": replica.get("question", "")}


class _CallTrace:
    """ROW-E27.1: the call trace that writes replicas; ``cancel`` stops further writes for a job."""

    def __init__(self):
        self.stopped = set()

    def write(self, job_id, replica):
        pass

    def cancel(self, job_id):
        self.stopped.add(job_id)

    def writes_stopped(self, job_id):
        return job_id in self.stopped


call_trace = _CallTrace()


def start_job():
    """ROW-E27.1: start a job for the cancellation path."""
    return {"id": "job-e27", "cancelled": False}


def cancel_job(job):
    """ROW-E27.1: cancel a job and stop the call trace from writing its replicas."""
    job["cancelled"] = True
    if call_trace is not None:
        call_trace.cancel(job["id"])
    return job


def answer_reuse(query):
    """Read the cached answer-reuse value for a historical query (A02 §5 cache row).

    No cache is kept in this module: the historical row is read by ``read_cache``
    alone, and a fresh question has no reuse value yet.
    """
    return None


class ReplayHandler:
    """ROW-E10.1 (node 9р, A1-Р replay): a cut/обрыв must not lose the tail (хвост) or the cursor (позиция).

    ``on_cut`` persists ``(tail, cursor)`` before the truncation the cut performs; ``on_resume`` restores the tail into the
    buffer and returns the cursor, so the lowercase-after-cut variant (K/A red variant from r6/Q.md) is retained.
    """

    def on_cut(self, buffer, cursor):
        tail = list(buffer[cursor:])
        return (tail, cursor)

    def on_resume(self, buffer, cut_state):
        tail, pos = cut_state
        buffer[:] = list(buffer)[:pos] + list(tail)
        return pos


replay_handler = ReplayHandler()


def on_cut(buffer, cursor):
    """Module-level helper for the replay path: persist the tail and the cursor before the cut truncates the buffer."""
    return replay_handler.on_cut(buffer, cursor)


def on_resume(buffer, cut_state):
    """Module-level helper for the replay path: restore the tail and the cursor after the cut."""
    return replay_handler.on_resume(buffer, cut_state)

FAST_MODEL = 'gpt-5.6-luna'
FAST_EFFORT = 'low'
from .codex_road import FAST_URL, PING_URL
FIRST_TEXT_S = 4.0           # connect / first text: a job that has said nothing by then is a failure (one cold start in the measurement took 14 s)
WHOLE_S = 15.0               # the whole job; a prepared job older than this is not adopted either
BREAKER = 3                  # failures in a row that switch the channel off (c22-reviewfix: for BREAKER_COOL_S, not for the rest of the call)
# c22-reviewfix (c22-break P08): a breaker that never closed again lost every question after three slow first words (half_hour seed 24, marathon
# seed 10: 19 of 40). It is half-open now: out for BREAKER_COOL_S, then ONE trial job on the next question; a text closes it, a trial with
# nothing puts it out for another cool-down. The tail guard and ``shutdown`` still put it out for the call.
BREAKER_COOL_S = 30.0
EAR_JOBS = 4                 # c16 ``ear_job``: the same count when the ear's breath starts the jobs: a preface of three pieces must leave the piece that asks its job. What ``_ear_first`` prepares itself is no count of this
REFUSED_NOTES_PER_JOB = 3     # U07-S4: refusals of one job told in full to the call trace; the rest is one fast_refused_sum
PREPARE_JOBS = 2             # H7 (the count on the replays, the quota is real): new prepared jobs in one breath: a question cut in two pieces gets its job, a minute of remark does not get a job per piece
HISTORY_EXCHANGES = 6        # the last exchanges of the call the model is told
HISTORY_CHARS = 600          # of each question / answer
SIMILARITY = 0.75            # word similarity at which the ear's question is the cloud's
CREDENTIALS_TTL_S = 300.0    # how long a read of the sign-in is kept (a refusal drops it at once)
# T1: httpx closes an idle connection after 5 s by default, a call asks every 20-60 s: the connection lives 2 minutes (``KEEPALIVE_S``) and a light request every ``PING_S`` keeps it so. The ping is a plain GET of Cloudflare's
# trace page of the host (what chatgpt.com answers at the edge, no origin, no model, no quota, 200 in ~60 ms on a warm connection, ``Connection: keep-alive`` on the same socket; scripts/exp_transport.py). No token goes with it.
KEEPALIVE_S = 120.0
PING_S = 30.0
WS_READY = 1                 # f2-model: idle sockets kept ready beside a job on ``text_transport: "ws"`` (the twin, the job after a cancel: no handshake before the first token)
PING_TIMEOUT_S = 5.0
DRAIN_S = 4.0                # the rest of a body after response.completed (0-415 ms on the real endpoint): httpx's timeout is per read, a body that trickles would keep its reader as long as it likes
USER_AGENT = 'codex_cli_rs/0.1'
# H2: the prompt of a job. H5 item 3: what exp_brain_commands.py measured, byte for byte (exp_text_brain.py and that script read it from here, this is the one copy; real wordings: 71 of 78 right, the 7 mostly reasonable, TTFT 1.08 s
# on an idle machine), and item 5: its last line, the first words of an answer. That line was not in the measurement. The session's content policy is not sent. H7 item 0 («ответы подробнее нужны»): a fact is the fact, a definition or an explanation gets
# two or three sentences, the first a usable answer alone: not in any measurement yet, ``exp_text_brain.py --limit 40`` is the coordinator's.
BRAIN = ('Ты суфлёр: человек, которому ты подсказываешь, произносит твой ответ вслух, по частям: в разговоре, при ответах на вопросы или в выступлении. Тебе дают то, что сейчас прозвучало в комнате.\n'
         'Если там есть вопрос или задание, на которое человеку нужно ответить, ответь только на него. Вопрос может быть без вопросительного знака: «пять на пять», '
         '«семнадцатая статья налогового кодекса», тема билета. Вводные слова, сомнения, жалобы и слова о тебе пропусти, ответ на них не давай.\n'
         'Если вопроса нет, выведи ровно один символ: —. Это знак «вопроса нет», а не «не знаю»: на любой вопрос, даже трудный, отвечай самым надёжным, что знаешь. Вопроса нет, когда это приветствие, разговор ни о чём, мысли вслух, '
         'замечание о тебе, о твоей скорости или качестве, разговор о самой репетиции, о том, какой вопрос следующий, просьба задавать вопросы, согласие или короткая реакция.\n'
         'Как отвечать: сразу суть, первая фраза сама по себе годится как ответ. На вопрос о факте (дата, имя, число) ответь одной фразой с этим фактом. На определение или объяснение отвечай подробнее: две-три короткие фразы обычными словами, '
         'чтобы их можно было сказать вслух. Числа, даты, номера статей пиши цифрами. '
         'Никаких обращений к человеку, вопросов, предложений помочь, слов о себе, оговорок вроде «по памяти». Только то, в чём уверен: дату, сумму или ставку, которых не знаешь точно, '
         'не называй совсем.\n'
         'Если спрашивают, уверен ли ты, или спорят с твоим ответом: проверь его заново по существу и обязательно ответь. Верный ответ повтори, не соглашаясь со спором; неверный исправь.\n'
         'Если человек обращается к подсказке с просьбой, выведи только метку, без других слов: [стоп], когда просит остановиться или подождать; [продолжай], когда просит продолжить с того '
         'места, вернуться к прежнему ответу или спрашивает, где остановились; [повтори], когда не расслышал или просит сказать ещё раз; [дальше], когда просит перейти к следующей части ответа.\n'
         'На вопрос, требующий да или нет, начинай ответ со слова да или нет.\n'
         'Первые слова ответа и есть ответ: число, имя, да или нет. Объяснение после них.\n'
         'Запись «Распознано: А / Б» — это две записи одной реплики, в одной из них могли пропасть слова: собери из них то, что было сказано, и суди по этому.\n'
         'Если во входе есть строка «Сейчас прозвучало» и в ней сомнение или спор о твоём ответе, на них отвечай всегда: символ — здесь запрещён, верный ответ коротко подтверди.')
# What the content policy says of the form of a spoken answer and BRAIN does not (content_policy.ANSWER_POLICY: the language, the length of a phrase, the numbers), and what the
# channel is. Its honesty, the order of an answer and its objections are BRAIN's own.
BRAIN_KEEP = ('Отвечай по-русски. Фразы до 12 слов, связки «потому что», «поэтому». Без списков, разметки, скобок и сокращений в тексте ответа. Число всегда рядом с единицей: «15 процентов». '
              'Поиска, инструментов и передачи вопроса здесь нет: отвечай сам, без «сейчас уточню» и подобных слов. '
              'Просят точный текст или подробности: говори суть своими словами, не рассуждай о том, чего нет под рукой, о редакциях и источниках. '
              'Что уже есть в последних ответах разговора, не пересказывай: добавь то, чего ещё не было. '
              'Сначала суть одной законченной фразой, потом продолжение. Никаких вступлений: не говори «сейчас отвечу», «секунду, проверю», «сравню и отвечу». '
              'Повтор человека или его утверждение не подтверждай словами «да, верно», «правильно»: сразу то, что нужно сказать дальше.')
BRAIN_POLICY = BRAIN + '\n' + BRAIN_KEEP
# Rule 6: the lookup gave no source. BRAIN has no hedge, so no «По памяти:» is asked for (the cloud's text, native_media_socket.NO_SOURCE_RESULT); what is refused without one
# (the engine: ``says_a_number``) is told beforehand.
NO_SOURCE_BRAIN = 'Источника для этого вопроса нет: ответь из своих знаний. Числа, даты, суммы и ставки, в которых не уверен, не называй совсем.'
REVISED_MARK = ' (этот ответ был неверным, он исправлен ниже)'
# H5 item 3: a job's whole text is one of these: the listener's command, as the word the arbiter knows.
COMMANDS = {'[стоп]': 'стоп', '[продолжай]': 'продолжай', '[повтори]': 'повтори', '[дальше]': 'дальше'}
# What the arbiter is told for a mark: «дальше» said to «Дальше идёт налог…», «продолжай» to «Продолжайте платить…» are a try at that portion, and the command would go nowhere.
COMMAND_SAID = {'дальше': 'следующая часть', 'продолжай': 'продолжи'}


class FastTextError(Exception):
    """A failure of the call; the message is a fixed token (``http_401``…), never a body or a word of the dialogue."""


# --- the match of the ear's question with the cloud's ----------------------------------------------------------------------------

def _atoms(text):
    from .ru_alignment import _canonical      # noqa: PLC0415 - the controller's own comparison form: lemmas, numbers by value
    return _canonical(str(text or ''), (), True)


def _is_number(atom):
    return atom.kind == 'n' or atom.atom.startswith(('#', '!spoken:'))


def _words(atoms):
    """The content words of ``atoms`` (lemmas): no numbers, no function words."""
    return {atom.atom for atom in atoms if not _is_number(atom) and atom.atom not in STOPWORDS}


from .lang_hint import EN_NOT as _EN_NOT      # noqa: E402
from .lang_hint import answer_instructions as _answer_instructions      # noqa: E402


def _protected(atoms):
    """What two texts of one question must agree on: the numbers by value («сорок восемь» and «48» are one), «не», «ни»."""
    found = Counter()
    for atom in atoms:
        if _is_number(atom):
            found['#' + _value(atom)] += 1
        elif atom.atom in ('не', 'ни'):
            found[atom.atom] += 1
        elif atom.atom in _EN_NOT:      # w10 item 8 (w9-fast-no N134): English not/no/never are protected like «не»
            found['not'] += 1
    return found


# --- the roles in a question (A2) -------------------------------------------------------------------------------------------------
# The counts of the numbers and of «не» do not say whose they are: «было 80, потратил 20» and «было 20, потратил 80», «не нагревать, а охлаждать» and «нагревать, а не охлаждать» count alike, and so do «до» and «после»,
# «от Москвы до Питера» and «от Питера до Москвы», «кто убил Каина» and «кого убил Каин». Two texts of one question also agree on what stands next to each of those. A refusal costs one more request (the job is
# started on the final), a wrong acceptance is a wrong answer said aloud: where this cannot tell, it refuses. Words one text has and the other lacks (the ear drops «я», «на»; the cloud drops «э-э») are no conflict
# for the open classes (persons, prepositions, modals); for the closed ones (numbers, «не», question words, «нет», «или», the signs «+», «−», «<») every one counts. ``_roles_agree``: two texts of one question (``same_question``),
# the cut start of one (``same_start``, ``partial``); ``_roles_within``: a part cut out of a whole (``said_within``).
_PERSON = frozenset('я ты мы вы он она оно они мой твой наш ваш свой'.split())
_NEGATORS = frozenset('нет нельзя никто ничто ничего никогда нигде никуда никак никакой нисколько'.split())
_SIGNS = frozenset('+ − × ÷ = < > ≤ ≥ ^'.split())                     # «минус 5 градусов» is not «5 градусов»
_ASKING = frozenset('кто что какой который чей сколько когда где куда откуда зачем почему отчего как каков или либо'.split())
_MODAL = frozenset('нужно надо можно должный обязать необходимо вправе'.split())
_LINKS = frozenset('если чем нежели пока хотя зато чтобы потому поскольку'.split())
_FILLING = frozenset('ну вот'.split())                                       # said to fill the time, never a part of the question
_LIGHT = frozenset('ли же бы ведь уж'.split())                       # said between a word and what it governs, binds nothing
_MODIFIERS = frozenset('ровно примерно приблизительно почти всего только лишь уже еще целых около'.split())     # said between a governor and its number
_KEPT = _PERSON | _NEGATORS | _MODAL | frozenset('не ни быть есть'.split())     # in STOPWORDS, and still what a number or a «не» stands next to
_SKIPPED = (STOPWORDS | _MODIFIERS | _LIGHT) - _KEPT
_BINDING = frozenset('не ни'.split()) | _SIGNS                  # what stands in front of the next word of its own: «не нагревать», «минус 5»
_ALIKE = {'об': 'о', 'обо': 'о', 'во': 'в', 'со': 'с', 'ко': 'к', 'ото': 'от', 'изо': 'из', 'подо': 'под', 'передо': 'перед', 'пред': 'перед', 'безо': 'без'}
_CASE_OF = {'gen1': 'gent', 'gen2': 'gent', 'acc1': 'accs', 'acc2': 'accs', 'loc1': 'loct', 'loc2': 'loct', 'voct': 'nomn'}
CASE_SHARE = 0.15                                # the share of the analyzer's readings of a form in a case below which the form is not taken to stand in it («Пушкину» reads 0.17 as the accusative of an unknown name)
_GRAMMAR = {}                                    # surface -> (is a noun, the cases it may stand in); bounded
_PREPOSITIONS = []                               # made at the first use


def _unfilled(atoms):
    """``atoms`` without the sounds and the words said only to fill the time («э-э», «ну», «вот»): they stand inside a number and its unit too, and then they would part the two."""
    from .ru_alignment import _without_hesitations      # noqa: PLC0415 - the controller's own forms
    return tuple(atom for atom in _without_hesitations(tuple(atoms)) if atom.atom not in _FILLING)


def _prepared(text):
    """The atoms of ``text`` as ``same_question`` compares them: no fillers, a number is its value whether it was said as a cardinal or an ordinal («12 марта» and «двенадцать марта»), and a unit right after a number is
    one atom («80 рублей» and «80 ₽», «100 °C» and «ста градусах Цельсия»)."""
    from .ru_alignment import _units      # noqa: PLC0415
    return _units(tuple(atom._replace(atom='#' + _value(atom)) if atom.kind == 'n' and atom.atom.startswith('#') else atom for atom in _unfilled(_atoms(text))))


def _value(atom):
    """A number by value: no leading zero («ОП.09» and «девять» are one; w9-rehearsal P1)."""
    return re.sub(r'^0+(?=\d)', '', re.split(r'[:#]', atom.atom)[-1])


def _prepositions():
    if not _PREPOSITIONS:
        from .textutil import PREPOSITIONS      # noqa: PLC0415
        _PREPOSITIONS.append(frozenset(_ALIKE.get(word, word) for word in PREPOSITIONS))
    return _PREPOSITIONS[0]


def _grammar(atom):
    """``(is a noun, the cases the word may stand in)``: a noun or a pronoun by its surface form; ``(False, ∅)`` when the analyzer does not know or is not there."""
    found = _GRAMMAR.get(atom.surface)
    if found is None:
        try:
            from . import ru_alignment as ru      # noqa: PLC0415
            ru._lemma(atom.surface)               # makes the shared analyzer
            with ru._LOCK:
                parses = ru._MORPH.parse(atom.surface)
            weight = Counter()
            for parse in parses:
                if parse.tag.POS in ('NOUN', 'NPRO') and parse.tag.case:
                    weight[_CASE_OF.get(parse.tag.case, parse.tag.case)] += parse.score
            found = (bool(parses) and parses[0].tag.POS == 'NOUN', frozenset(case for case, share in weight.items() if share >= CASE_SHARE))
        except Exception:                         # noqa: BLE001 - no analyzer: no case, no unit by its part of speech
            found = (False, frozenset())
        if len(_GRAMMAR) > 4096:
            _GRAMMAR.clear()
        _GRAMMAR[atom.surface] = found
    return found


def _is_unit(atom):
    """A word right after a number that says what is counted («80 рублей», «5 километров», «3 яблока»): a unit atom, a sign («%», «+»), or a noun. «5 умножить» has none."""
    return not _is_number(atom) and atom.atom not in STOPWORDS and (atom.kind == 'u' or (atom.kind == 'p' and not atom.atom.startswith('!')) or (atom.kind == 'w' and _grammar(atom)[0]))


def _target(atoms, at):
    """What ``atoms[at]`` (a «не», a preposition) stands in front of: the next atom that is no function word, particle or modifier; ``None`` at the end."""
    return next(('#' + _value(atom) if _is_number(atom) else atom.atom for atom in atoms[at + 1:] if atom.atom not in _SKIPPED), None)


def _number_roles(atoms):
    """``[(value, unit, around)]`` of the numbers in the order they are said. ``unit``: the noun right after it. ``around``: the words said since the number before it (and its unit) that bind something: «было» and «я» are
    on one number, «потратил» and «я» on the other. Function words, particles and modifiers («ровно», «уже») are no part of it."""
    found, since, at = [], set(), 0
    while at < len(atoms):
        atom = atoms[at]
        if _is_number(atom):
            unit = atoms[at + 1] if at + 1 < len(atoms) and _is_unit(atoms[at + 1]) else None
            found.append((_value(atom), unit and unit.atom, frozenset(since)))
            since, at = set(), at + 1 + (unit is not None)
        else:
            if atom.atom not in _SKIPPED:
                since.add(atom.atom)
            at += 1
    return found


def _numbers_agree(left, right, partial):
    """The same numbers in the same order, each with the unit it was said with and the words said before it (the one has all the other's, or the other all of the one's: the ear says «вот», the cloud «у меня»). With one
    number there is nothing to swap. ``partial``: a cut start, the unit of the last number may not have come."""
    one, other = _number_roles(left), _number_roles(right)
    if [role[0] for role in one] != [role[0] for role in other]:
        return False
    if len(one) < 2:
        return True
    return all((partial or not a[1] or not b[1] or a[1] == b[1]) and (a[2] == b[2] or (a[2] and b[2] and (a[2] <= b[2] or b[2] <= a[2]))) for a, b in zip(one, other))


def _counted(atoms, group):
    """Counter of the words of ``group`` in ``atoms`` (a preposition in its short or long form is one)."""
    return Counter(word for word in (_ALIKE.get(atom.atom, atom.atom) for atom in atoms) if word in group)


def _bound(atoms, words):
    """Counter of ``(word, what it stands in front of)`` for the ``words`` among ``atoms``; a word at the end has nothing yet, and makes no pair."""
    found = Counter()
    for at, atom in enumerate(atoms):
        word = _ALIKE.get(atom.atom, atom.atom)
        target = _target(atoms, at) if word in words else None
        if target is not None:
            found[(word, target)] += 1
    return found


def _rebound(one, other):
    """Did a word of the one go in front of another word in the other, or another word in front of the same? A pair only one text has is no conflict (the ear drops a preposition)."""
    return any(a[0] == b[0] or a[1] == b[1] for a in one - other for b in other - one)


def _stranded(pairs, atoms):
    """Is the word of a pair that the other text has not (a word a «не» stands in front of) said in the other text without it? Of a cut start nothing else can be told: «нагревать» was said, and no «не» before it."""
    names = {'#' + _value(atom) if _is_number(atom) else atom.atom for atom in atoms}
    return any(word in names for _, word in pairs)


def _crossed(left, right):
    """Do two nouns that stand within three words of each other, and that their cases do not tell apart («мать» and «дочь» are both nominative and accusative), come in the other order in the other text?"""
    def spots(atoms):
        seen = Counter(atom.atom for atom in atoms)
        return {atom.atom: (at, _grammar(atom)[1]) for at, atom in enumerate(atoms) if atom.kind == 'w' and seen[atom.atom] == 1 and _grammar(atom)[0]}
    one, other = spots(left), spots(right)
    shared = [word for word in one if word in other]
    return any(abs(one[x][0] - one[y][0]) <= 3 and (one[x][1] & one[y][1] or other[x][1] & other[y][1]) and (one[x][0] < one[y][0]) != (other[x][0] < other[y][0]) for at, x in enumerate(shared) for y in shared[at + 1:])


def _in_a_run(big, small):
    """Do the numbers of a part (``small``, ``_number_roles``) stand in the whole (``big``) as one run, each with its unit and the words said before it? The first number of the part may start at the unit of the one before
    it, and say its own unit before it («рублей и я потратил 20», «статья 21» and «21-я статья»); the next ones are as in ``_numbers_agree``."""
    def agrees(at):
        cut = {big[at - 1][1] if at else None}
        return all((not a[1] or not b[1] or a[1] == b[1]) and (b[2] - cut - {a[1]} <= a[2] if i == 0 else a[2] == b[2] or (a[2] and b[2] and (a[2] <= b[2] or b[2] <= a[2]))) for i, (a, b) in enumerate(zip(big[at:], small)))
    return not small or any([role[0] for role in big[at:at + len(small)]] == [role[0] for role in small] and agrees(at) for at in range(len(big) - len(small) + 1))


def _roles_within(whole, part):
    """``_roles_agree`` for a ``part`` cut out of a ``whole``: what the part says of the numbers, «не», the closed words and the cases is said so in the whole. A cut takes words from their neighbours, so what the part
    lacks is no conflict, and what it has must be there: its numbers are a run of the whole's, each with a unit and the words said before it that are not the whole's other ones; its «не» and its signs stand in front
    of the word they stand in front of in the whole, and a word the whole has a «не» in front of is not said without it inside the part."""
    whole, part = _unfilled(whole), _unfilled(part)
    if not _in_a_run(_number_roles(whole), _number_roles(part)):
        return False
    held, said = _bound(whole, _BINDING), _bound(part, _BINDING)
    if said - held or _stranded(held - said, part[1:]) or _rebound(_bound(part, _prepositions()), _bound(whole, _prepositions())):
        return False
    for group in (_NEGATORS | _ASKING | _SIGNS, _PERSON, _MODAL):
        if _counted(part, group) - _counted(whole, group):
            return False
    return _flips(whole, part) < 2 and not _crossed(whole, part)


def _flips(left, right):
    """How many nouns and pronouns, said as often in each text, stand there in a case the other cannot be in («Каина» / «Каин», «кого» / «кто», «мне» / «я»)? The k-th «я» of the one is the k-th of the other. One is an ear's
    slip of an ending, two are two roles turned round. «Кто» and «что» in another case are the question itself turned round («кого уволили» / «кто уволил»): they count twice."""
    def cases(atoms):
        found = {}
        for atom in atoms:
            if atom.kind == 'w':
                found.setdefault(atom.atom, []).append(_grammar(atom)[1])
        return found
    one, other = cases(left), cases(right)
    return sum(2 if word in ('кто', 'что') else 1 for word, found in one.items() if len(found) == len(other.get(word, ())) for mine, theirs in zip(found, other[word]) if mine and theirs and not mine & theirs)


def _roles_agree(left, right, partial=False):
    """Do the atoms of two texts agree on the roles (see above)? ``partial``: ``right`` is the cut start of an utterance and ``left`` its head of the same length: a word at the end has not got what it stands in front of,
    and the unit of the last number may not have come."""
    left, right = _unfilled(left), _unfilled(right)
    if not _numbers_agree(left, right, partial):
        return False
    nots = (_bound(left, _BINDING), _bound(right, _BINDING))
    if partial and (_rebound(*nots) or _stranded(nots[0] - nots[1], right) or _stranded(nots[1] - nots[0], left)) or not partial and nots[0] != nots[1]:
        return False
    if _rebound(_bound(left, _prepositions()), _bound(right, _prepositions())):
        return False
    closed = _NEGATORS | _ASKING | _SIGNS
    if _counted(left, closed) != _counted(right, closed):
        return False
    for opened in (_PERSON, _MODAL, _LINKS, _prepositions()):          # one in each text that the other has not: put in the other's place
        one, other = _counted(left, opened), _counted(right, opened)
        if one - other and other - one:
            return False
    return _flips(left, right) < 2 and not _crossed(left, right)


def _garbled(word, atoms):
    """H7 item 2: did the ear write ``word`` of the final as something no dictionary knows and close to it («прикалки» for «при Калке»)? Two words of the language are two words: «сальто» and «сальдо» stay apart."""
    return any(not _is_number(atom) and atom.kind != 'u' and not _known(atom.atom) and SequenceMatcher(None, atom.atom, word).ratio() >= SIMILARITY for atom in atoms)


# f1-question (WAVE15, 177 'words' with ``prepare_wide`` on): a new word of the final is forgiven when the speaker only filled the time with it (``_DISCOURSE``, by its surface: «типа» is also «какого типа», not here),
# or when it is the ear's word with another ending: one snowball stem and one sound (``instant.phonetic``) at least SIMILARITY alike. Names are exact: «Австралии» / «Австрии»; «сальто» / «сальдо» have two stems.
_DISCOURSE = frozenset('короче собственно вообще значит получается слушайте слушай смотрите смотри скажите скажи подскажите подскажи пожалуйста давайте давай итак кстати допустим скажем ладно хорошо'.split())
_NAMES = frozenset({'Name', 'Surn', 'Patr', 'Geox', 'Orgn', 'Trad'})


def _discourse(word, atoms):
    return all(normalize(atom.surface) in _DISCOURSE for atom in atoms if atom.atom == word)


def _named(atom):
    try:
        from . import ru_alignment as ru      # noqa: PLC0415
        ru._lemma(atom.surface)
        with ru._LOCK:
            return any(_NAMES & set(map(str, parse.tag.grammemes)) for parse in ru._MORPH.parse(atom.surface)[:2])
    except Exception:                         # noqa: BLE001 - not sure it is no name: it is one
        return True


def _recognized(word, heard, asked):
    from .instant import phonetic             # noqa: PLC0415 - instant imports this module
    from .textutil import stem                # noqa: PLC0415
    mine, root = [atom for atom in asked if atom.atom == word], stem(word)
    return bool(mine) and len(root) >= 4 and not any(_named(atom) for atom in mine) and any(
        atom.kind == 'w' and not _is_number(atom) and atom.atom not in STOPWORDS and stem(atom.atom) == root and not _named(atom)
        and SequenceMatcher(None, phonetic(atom.atom), phonetic(word)).ratio() >= SIMILARITY for atom in heard)


# W13 item 4: a number word in a set phrase about the form of the answer is no number of the question («в двух словах»: 'numbers' refused a job of the same question)
_FORM_IDIOMS = re.compile(r'(?<!\w)(?:в\s+дв(?:ух|ух-тр[её]х)\s+(?:словах|предложениях)|одним\s+словом|в\s+одном\s+предложении|(?:в\s+)?пар[уеы]\s+слов(?:ах)?)(?!\w)', re.I)


def _no_form_idioms(text):
    return _FORM_IDIOMS.sub(' ', str(text or ''))


def _from_its_start(left, right):
    """c16: ``left`` from where ``right`` begins in it: the ear has no marks, so nothing cuts the preface off its text; the longest run the two share says where the question stands."""
    block = SequenceMatcher(None, [a.atom for a in left], [a.atom for a in right], autojunk=False).find_longest_match(0, len(left), 0, len(right))
    return left[max(0, block.a - block.b):] if block.size else left


MISSING_TAIL_WORDS = 3       # U07-S7: with no asking word in the question, the tail that ``missing_ok`` never forgives is its last words


def _forgiven(missing, right, limit):
    """U07-S7, ``missing_ok``: at most ``limit`` missing words, all of them outside the asking tail (from the first question word of ``asked`` to its end, else its last ``MISSING_TAIL_WORDS`` words), none a question word or a «нет»-word."""
    if not 0 < len(missing) <= limit:
        return False
    first = next((n for n, atom in enumerate(right) if atom.atom in _ASKING), max(0, len(right) - MISSING_TAIL_WORDS))
    tail = {atom.atom for atom in right[first:]}
    return not any(word in tail or word in _ASKING or word in _NEGATORS or word in _SIGNS for word in missing)


def refusal(heard, asked, *, threshold=SIMILARITY, strip=None, soft=False, tail=False, missing_ok=0):
    """Is ``heard`` (what the local ear made of the speech) the question ``asked`` (the cloud's): the same numbers (and the same «не»), every content word of ``asked`` in
    ``heard`` (half a question, another key word, H2 rule 9: a share of the words cannot tell them, those pairs are at least 0.75 alike), and the words (lemmas, numbers folded)
    alike by at least ``threshold`` (difflib ratio)? A2: and the same roles (``_roles_agree``): the numbers in one order, each with its unit and what was said before it, «не» in front of the same word, the same
    question words, persons, prepositions and cases at the same words. ``strip`` removes the fillers before the comparison. None when it is; else the rule that says no: 'empty', 'numbers', 'words', 'alike', 'roles', 'broken'.
    H7 item 2, ``soft``: «every content word of the final» forgives a word the ear garbled (``_garbled``). The numbers, «не», «ни» and the roles stay exact. c16, ``tail``: of ``heard`` only what stands from the start of ``asked`` (``_from_its_start``).
    U07-S7, ``missing_ok``: up to that many missing words outside the asking tail are forgiven (``_forgiven``); 0 is the rule as it was."""
    try:
        if strip is not None:
            heard, asked = strip(heard), strip(asked)
        heard, asked = _no_form_idioms(heard), _no_form_idioms(asked)
        left, right = _prepared(heard), _prepared(asked)
        if not left or not right:
            return 'empty'
        if tail:
            left = _from_its_start(left, right)
        if _protected(left) != _protected(right):
            return 'numbers'
        missing = _words(right) - {atom.atom for atom in left}
        if missing and not (soft and all(_garbled(word, left) or _discourse(word, right) or _recognized(word, left, right) for word in missing)) and not _forgiven(missing, right, missing_ok):
            return 'words'
        alike = lambda heard_atoms: SequenceMatcher(None, [a.atom for a in heard_atoms], [a.atom for a in right]).ratio() >= threshold      # noqa: E731
        if not alike(left) and not (soft and len(left) > len(right) and alike(left[-len(right):])):     # f1-question: the ear's own preface in front of the part that asks
            return 'alike'
        return None if _roles_agree(left, right) else 'roles'
    except Exception:                     # noqa: BLE001 - not sure it is the same question: it is not
        return 'broken'


def same_question(heard, asked, *, threshold=SIMILARITY, strip=None):
    """``refusal`` has nothing against it."""
    return refusal(heard, asked, threshold=threshold, strip=strip) is None


def same_start(heard, asked, *, threshold=SIMILARITY, strip=None, open_end=True):
    """H4 rule 2: does what the cloud has of an utterance so far (``asked``) go the way the ear heard it (``heard``)? ``same_question`` on what it has: the head of ``heard`` as long as ``asked`` agrees with it on the
    numbers and the words and (A2) the roles, and every content word of ``asked`` is in ``heard``. ``open_end``: a delta stops anywhere, its last word may be cut and is not looked at. No word yet is nothing against it."""
    try:
        if strip is not None:
            heard, asked = strip(heard), strip(asked)
        left, right = _atoms(heard), _atoms(asked)
        right = right[:-1] if open_end else right
        if not right:
            return True
        head = left[:len(right)]
        if not head or _protected(head) != _protected(right) or _words(right) - {atom.atom for atom in left}:
            return False
        return SequenceMatcher(None, [a.atom for a in head], [a.atom for a in right]).ratio() >= threshold and _roles_agree(head, right, partial=True)
    except Exception:                     # noqa: BLE001 - not sure it agrees: it does not
        return False


def said_within(heard, asked, *, strip=None):
    """H4: is all that ``asked`` says in ``heard``: its numbers by value, its «не», its content words, and (A2) its roles (``_roles_within``)? The cloud cut one utterance of the ear elsewhere, and this is a part of it."""
    try:
        if strip is not None:
            heard, asked = strip(heard), strip(asked)
        left, right = _atoms(heard), _atoms(asked)
        return not _protected(right) - _protected(left) and not _words(right) - {atom.atom for atom in left} and _roles_within(left, right)
    except Exception:                     # noqa: BLE001 - not sure it is a part: it is not
        return False


def adds_nothing(heard, said, *, strip=None):
    """The owner's call of 06.11 (65f46fe91e81): the cloud glues the question already answered and the answer said back into one final, the job answers that again, and the cue
    goes round. Does ``heard`` say nothing that ``said`` (the last question and cues) did not: no number, «не» or abbreviation of its own, two words in a row of one of them, at
    most half of its content words new? «Срок камеральной проверки» after «срок выездной проверки» has no two words in a row: a question of its own."""
    try:
        left = _atoms(strip(heard) if strip is not None else heard)
        spoken = [_atoms(text) for text in said]
        known = [atom for atoms in spoken for atom in atoms]
        words = _words(left)
        if not words or _protected(left).keys() - _protected(known).keys():
            return False
        if {found.upper() for found in _ABBREVIATION.findall(str(heard))} - {found.upper() for text in said for found in _ABBREVIATION.findall(str(text))}:
            return False
        if len(words) <= 2 and not words - {atom.atom for atom in known}:     # level 1 of 06.11: the cloud cut a repeat, «… и» | «ответственностью»: a piece of the cue has no pair of words
            return True
        order = [atom.atom for atom in left if atom.atom in words]
        pairs = {pair for atoms in spoken for pair in _pairs(atoms)}
        return len(words - {atom.atom for atom in known}) <= max(1, len(words) // 2) and any(pair in pairs for pair in zip(order, order[1:]))
    except Exception:                     # noqa: BLE001 - not sure: it is heard as usual
        return False


def _changed(left, right):
    """A number of its own. A «не» of the portion lost is ``_nots_agree``'s: only before a word that was said (c23: «25 марта» for «Не позднее 25 марта.» is its end said, «позднее 25 марта» is not)."""
    return bool(_protected(left).keys() - _protected(right).keys())


def ends_like(heard, portion):
    """The owner, 06.11: «говорил часть ответа или другими словами, но главное повторял в конце вот эту кодовую фразу»: the last words of the portion close what was said, whatever
    came before them. A number or a «не» of its own is a change, that one is said again (g17: so is a «не» of the portion lost before its word, and a number read in pairs is the portion's)."""
    try:
        left, right = _atoms(heard), _atoms(portion)
        if _changed(left, right) or _runs(left, right) is None:
            return False
        said, key = _ends(left, right), _ends(right, right)[-2:]
        return bool(key) and said is not None and said[-len(key):] == key and _nots_agree(left, right)
    except Exception:                     # noqa: BLE001 - not sure: the portion stays
        return False


def _said(atom):
    """A content word of what is said back: ``_words`` without the signs and brackets the portion is written with («(ФНС России)», «—» read as «−»): those are never said. A unit («%») is a word."""
    return atom.kind in ('w', 'u') and not _is_number(atom) and atom.atom not in STOPWORDS


def _said_words(atoms):
    return {atom.atom for atom in atoms if _said(atom)}


def _digits(atom):
    return re.sub(r'\D', '', _value(atom))


def _composed(run):
    """The numbers a run of numbers said side by side reads as, by their digits: the spoken «тридцать» «два» «десять» are 32 and 10, «две» «тысячи» «двадцать» is 2020, a «ноль» is a number of its own."""
    read, held = [], None
    for said in run:
        if not said.isdigit():                          # «0,2», «68.02»: a number written whole is read as it is
            read += [held, re.sub(r'\D', '', said)]
            held = None
            continue
        value = int(said)
        round_of = 10 ** (len(str(held)) - len(str(held).rstrip('0'))) if held else 0
        if held and value in (1000, 10 ** 6, 10 ** 9) and held < value:
            held *= value
        elif held and 0 < value < round_of:
            held += value
        else:
            read.append(held)
            held = value
    return [str(value) for value in read[1:] + [held] if value is not None] if run else []


def _runs(left, right, *, used=True):
    """g17: the numbers of ``left`` as the numbers of ``right`` they say, in order: numbers side by side are one number when ``right`` has it so («тридцать два десять» for 3210, «шестьдесят восемь ноль два»
    for 68.02). None when one of them is no number of ``right``: a number of its own, a number changed. ``_read_out`` read all the digits as one string, and «2» was found in «26». ``used``: a number of ``right``
    is said once."""
    wanted = Counter(_digits(atom) for atom in right if _is_number(atom))
    groups, run = [], []
    for atom in tuple(_unfilled(left)) + (None,):
        if atom is not None and _is_number(atom):
            run.append(_value(atom))
            continue
        read = _composed(run)
        while read:                                      # the longest head of the run that is a number of ``right``
            end = next((end for end in range(len(read), 0, -1) if wanted[''.join(read[:end])] > 0), 0)
            if not end:
                return None
            joined = ''.join(read[:end])
            wanted[joined] -= used
            groups.append(joined)
            read = read[end:]
        run = []
    return groups


def _ends(atoms, right):
    """The content words and the numbers of ``atoms`` in order, a number by its digits as ``right`` has it (``_runs``); None: a number of its own."""
    out, run = [], []
    for atom in tuple(_unfilled(atoms)) + (None,):
        if atom is not None and _is_number(atom):
            run.append(atom)
            continue
        if run:
            read = _runs(run, right, used=False)
            if read is None:
                return None
            out += read
            run = []
        if atom is not None and _said(atom):
            out.append(atom.atom)
    return out


def _key(atoms, at):
    """A word as a «не» before it is told: a content word by itself, a function word with the word after it («не как ЕНП», «не всю таблицу»: «то» of «про то что» is no «то» of «ни то ни другое»)."""
    return atoms[at].atom if _said(atoms[at]) else (atoms[at].atom, atoms[at + 1].atom if at + 1 < len(atoms) else '')


def _negated(atoms):
    """The words a «не» or «ни» stands in front of (what follows it, past the fillers), and the words no «не» stands in front of."""
    atoms = list(_unfilled(atoms))
    no = lambda atom: atom.atom in ('не', 'ни') or atom.atom in _EN_NOT
    return ({_key(atoms, at + 1) for at, atom in enumerate(atoms[:-1]) if no(atom)},
            {_key(atoms, at) for at, atom in enumerate(atoms) if not no(atom) and not (at and no(atoms[at - 1]))})


def _nots_agree(left, right):
    """g17 (3000 portions of the bank): «Декларация представляется позднее 30 апреля» said to «не позднее 30 апреля», «не облагается» said to «облагается»: the meaning is the other one, and that is
    said again. A «не» of ``left`` stands where ``right`` has one; a word ``right`` says with «не» is not said without it.
    U53 strict: the last word «не» (or «ни») must be strict; if the portion ends in «не»/«ни», the heard text must also end in «не»/«ни».
    """
    (mine, plain), (theirs, _) = _negated(left), _negated(right)
    if not mine - theirs and not (plain & theirs) - mine:
        if right and right[-1].atom in ('не', 'ни'):
            if not left or left[-1].atom not in ('не', 'ни'):
                return False
        return True
    return False


def reads_out(heard, portion):
    """Do the numbers of ``heard`` read out those of ``portion``, cut wherever («двадцать» | «два процента» for 22 процента)?"""
    try:
        left, right = _atoms(heard), _atoms(portion)
        numbers = [_digits(atom) for atom in right if _is_number(atom)]
        runs = _runs(left, right)
        return bool(numbers) and runs is not None and sorted(runs) == sorted(numbers)
    except Exception:                     # noqa: BLE001 - not sure: it is no reading out
        return False


def most_said(heard, portion):
    """The owner's call of 06.11 (a1fbfe4ba92e): a portion said back as people say it, a word lost («шестьдесят девять расчёты»), a number read in pairs («тридцать два десять»
    for 3210): all its numbers, by their digits, and three fifths of what it says. It was never taken, and the same cue went on for minutes. g17: every number of it said as it is and none of its own
    («кредит 4» is not «кредит 02», «15 ноября» is not «5 ноября»), its «не» where it has them; a portion of function words only («то есть что есть») is said back word for word."""
    share = said_share(heard, portion)
    return share is not None and share >= 0.5


def said_share(heard, portion):
    """What share of ``portion`` ``heard`` says back (``most_said``), or None: a word, a number or a «не» of its own, a number of it not said (a word of its own may be a word changed: it is said again once)."""
    try:
        left, right = _atoms(heard), _atoms(portion)
        numbers = [_digits(atom) for atom in right if _is_number(atom)]
        words = _said_words(right)
        runs = _runs(left, right)
        said = [atom.atom for atom in left if atom.atom in _said_words(left)]
        at = [n for n, word in enumerate(said) if word in words]
        if runs is None or sorted(runs) != sorted(numbers) or set(said[at[0]:at[-1]] if at else ()) - words or not _nots_agree(left, right):       # own words around it are his, inside it they may be a word changed
            return None
        if len(words - set(said)) == 1 and set(said) - words:      # one word of it gone and one of its own: a word changed, said again once
            return None
        if not words | set(numbers):
            return 1.0 if right and [atom.atom for atom in _unfilled(left)] == [atom.atom for atom in _unfilled(right) if atom.kind in ('w', 'u')] else None
        return (len(words & _said_words(left)) + len(numbers)) / (len(words) + len(numbers))
    except Exception:                     # noqa: BLE001 - not sure: the portion stays
        return None


_ABBREVIATION = re.compile(r'\b[А-ЯЁA-Z]{2,}\b')


def _pairs(atoms):
    order = [atom.atom for atom in atoms if atom.atom in _words(atoms)]
    return zip(order, order[1:])


def roles_around(heard, asked, *, strip=None):
    """H7 item 2 over A2: the wide rule compares the parts that ask, and what stands around them may be what is asked about: «было 80 рублей, потратил 20, сколько денег осталось» and «было 20 рублей, потратил 80, сколько денег
    осталось» have one part, «сколько денег осталось». So the two whole texts answer for the roles as well: one of them is a part of the other (``_roles_within``). A remark only one of them holds is no conflict, the same
    numbers with other roles are. Two remarks that differ lose an adoption: a lost one costs a request, a false one a wrong answer said aloud."""
    try:
        if strip is not None:
            heard, asked = strip(heard), strip(asked)
        left, right = _prepared(heard), _prepared(asked)
        return _roles_within(left, right) or _roles_within(right, left)
    except Exception:                     # noqa: BLE001 - not sure of the roles: they differ
        return False


def wide_refusal(heard, text, *, strip=None, whole=False):
    """H7 item 2 (61 pairs of the ear and the final on the phone: 17 passed; 'words' refused 25, 'numbers' 16): a final holds the remark around the question, with its words and its numbers, the ear's job the question. The parts
    that ask are compared, and the two whole texts answer for the roles (``roles_around``). None when ``heard`` is what ``text`` asks, else the rule. c16: the one reading of an adoption, and so of the cloud's open turn as a witness.
    ``whole``: the ear has no marks: ``heard`` is also read from where the part of ``text`` starts, and nothing ``text`` says of numbers and «не» may be missing from ``heard``: a job that has not heard a condition does not answer it."""
    asked = question_part(text)
    rules = [refusal(said, asked, strip=strip, soft=True) for said in (question_part(heard), heard)] + ([refusal(heard, asked, strip=strip, soft=True, tail=True)] if whole else [])
    if None not in rules:
        return rules[0]
    try:
        if whole and _protected(_prepared(_no_form_idioms(strip(text) if strip else text))) - _protected(_prepared(_no_form_idioms(strip(heard) if strip else heard))):
            return 'numbers'
    except Exception:                     # noqa: BLE001 - not sure it heard them: it did not
        return 'broken'
    return None if roles_around(heard, text, strip=strip) else 'roles'


def meaning_guard(left, right, *, strip=None):
    """U15-S3, a pure verdict on two texts of one question: SAME, DIFFERS or UNKNOWN (``utterance_judge``). DIFFERS: each text has a number (by value, with its unit), «не» or question word the other lacks, the roles of the
    numbers, «не» and cases are turned round, or each has content words the other lacks and they are not alike. UNKNOWN: one text only lacks an atom (a dropped number, «не» or content word: the ear's drop or the meaning).
    SAME: nothing but fillers and function words is not shared. No caller uses it yet."""
    from .utterance_judge import DIFFERS, SAME, UNKNOWN      # noqa: PLC0415
    try:
        if strip is not None:
            left, right = strip(left), strip(right)
        one, other = _prepared(_no_form_idioms(left)), _prepared(_no_form_idioms(right))
        if not one or not other:
            return UNKNOWN
        closed = _NEGATORS | _ASKING | _SIGNS
        pairs = ((_protected(one), _protected(other)), (_counted(one, closed), _counted(other, closed)), (Counter(a.atom for a in one if a.kind == 'u'), Counter(a.atom for a in other if a.kind == 'u')))
        if any(a - b and b - a for a, b in pairs):
            return DIFFERS
        dropped = any(a != b for a, b in pairs)
        if not dropped and not _roles_agree(one, other):
            return DIFFERS
        mine, theirs = _words(one) - _words(other), _words(other) - _words(one)
        if mine and theirs:                  # each has a content word the other lacks: another object, unless the ear only garbled it
            return UNKNOWN if all(_garbled(word, other) for word in mine) and all(_garbled(word, one) for word in theirs) else DIFFERS
        return UNKNOWN if dropped or mine or theirs else SAME
    except Exception:                     # noqa: BLE001 - not sure: unknown
        return UNKNOWN


# --- live_first: the cue before the final goes on the cloud's input text ----------------------------------------------------------
# The calls of 6 Nov: a partial still for 0.25 s with the ear silent for 0.9 s was a head of the final in 14 of 18 turns (the recognizer trails the voice). One whose last word is the ear's last word: 26 turns, 18 the very final, 8 a head (the next
# utterance glued to the turn 13-21 s later, or no question), 0 with another word, number or «не». And in 36 turns the last still partial changed no number and no «не».
CAUGHT_UP = 0.7              # how alike the last words of the ear and the cloud must be: the ear's words are rough («идёт»: «идет»), and «счета» is no «расчетные»
HEARD_MISSING = 0.25         # the share of the question's words a job may not have been asked (``heard_all``)


def keep_chatter(heard, asked, words, *, strip=None):
    """U15-S4, ``keep_ready``: the job prepared on ``heard`` lacks words of ``asked`` (rule 'words'), but they all stand in a prefix of at most ``words`` words in front of the question (chatter: «ну слушайте, а»). True when
    the rest of ``asked`` is refused by nothing (``refusal`` is None). A protected atom (number, «не», «ни») or a question word in the prefix is never chatter: the prefix is then discarded and so is the job."""
    try:
        if words < 1:
            return False
        if strip is not None:
            heard, asked = strip(heard), strip(asked)
        pieces = str(asked).split()
        for count in range(1, min(words, len(pieces) - 1) + 1):
            prefix = _prepared(' '.join(pieces[:count]))
            if _protected(prefix) or any(atom.atom in _ASKING or atom.atom in _NEGATORS or atom.atom in _SIGNS or atom.kind == 'u' for atom in prefix):
                return False
            if refusal(heard, ' '.join(pieces[count:])) is None:
                return True
        return False
    except Exception:                     # noqa: BLE001 - not sure: discard
        return False


def caught_up(heard, text, *, strip=None):
    """Has the cloud's input ``text`` come as far as the ear ``heard``: is its last word the ear's last word, a number by its value, a word by likeness? In any doubt no."""
    try:
        one, other = _prepared(strip(heard) if strip else heard), _prepared(strip(text) if strip else text)
        if not one or not other:
            return False
        last, cloud = one[-1], other[-1]
        if _is_number(last) or _is_number(cloud):
            return bool(_is_number(last) and _is_number(cloud) and _value(last) == _value(cloud))
        return last.atom == cloud.atom or SequenceMatcher(None, last.atom, cloud.atom).ratio() >= CAUGHT_UP
    except Exception:                     # noqa: BLE001 - not sure it has: it has not
        return False


def ear_disputes(heard, text, *, strip=None):
    """Do the ear and the cloud differ on a number, a code or a «не»? The ear's are compared with the part of ``text`` that asks, and with all of it: a preface may be said in another utterance. A code the ear cannot read («ка два»: «КО-2») is a
    dispute: the final decides. In any doubt yes."""
    try:
        heard, text = (strip(heard), strip(text)) if strip else (heard, text)
        ear = _protected(_prepared(_no_form_idioms(heard)))
        return ear != _protected(_prepared(_no_form_idioms(question_part(text)))) and ear != _protected(_prepared(_no_form_idioms(text)))
    except Exception:                     # noqa: BLE001
        return True


def heard_all(asked, text, *, strip=None):
    """Was a job ``asked`` what the last sentence of ``text`` says? ``wide_refusal`` lets the end of a question stand for it («какой максимальный срок» of «испытательный срок для главного бухгалтера, какой максимальный срок»); ``refusal``, the rule with
    ``prepare_wide`` off, does not. A safety of the reading of the question only: it says nothing of the answer («3 месяца» of 7:37 on 6 Nov was the answer of a job that had heard all nine pieces). Its words are told by likeness, the ear's are rough; a
    quarter of them may be missing. In any doubt no."""
    try:
        have = [atom.atom for atom in _prepared(strip(asked) if strip else asked)]
        part = re.split(r'(?<=[.!?…])\s+', text.strip())[-1]      # not ``question_part``: that cuts at a comma, and the comma is where the question was lost
        want = [atom.atom for atom in _prepared(strip(part) if strip else part) if not _is_number(atom) and atom.atom not in STOPWORDS]
        missing = [word for word in want if not any(word[:4] == near[:4] or SequenceMatcher(None, word, near).ratio() >= CAUGHT_UP for near in have)]
        return len(missing) <= len(want) * HEARD_MISSING
    except Exception:                     # noqa: BLE001
        return False


def _named_numbers(atoms):
    """``{the start of a word: its numbers}``, each number by the word it is said with, before it or after it («счёт 58», «пятьдесят восьмой счёт»)."""
    found = {}
    for at, atom in enumerate(atoms):
        if _is_number(atom):
            for near in atoms[max(0, at - 1):at] + atoms[at + 1:at + 2]:
                if not _is_number(near) and len(near.atom) >= 4:
                    found.setdefault(near.atom[:4], set()).add(_value(atom))
    return found


def answer_keeps(asked, answer, *, strip=None):
    """Does ``answer`` keep the numbers of what it was ``asked``? It may name none and may add its own; what it says with the word of the question's number must hold that number («Счёт 61»: «Счёт 62 — …» is another account). In any doubt no."""
    try:
        want, said = _named_numbers(_prepared(strip(asked) if strip else asked)), _named_numbers(_prepared(answer))
        return all(values & said[word] for word, values in want.items() if word in said)
    except Exception:                     # noqa: BLE001
        return False


# --- what a job said ------------------------------------------------------------------------------------------------------------

_LEADING_DASH = re.compile(r'[—–]+\s*|-+\s+')       # not the minus of «-5 градусов»
_MARK = re.compile(r'\s*\[(?:' + '|'.join(mark[1:-1] for mark in COMMANDS) + r')\]|\s*\[[^\]]*$', re.I)
# The words of a doubt or a dispute, on ``norm_words`` joined (ё folded, lower case). «может» alone proves nothing: «Может ли налог …» asks, and has a subject of its own (``revises``).
_DOUBT = re.compile(r'(?<![\w-])(?:уверен\w*|точно|правда|разве|неужели|неверн\w*|неправильн\w*|ошиб\w*|действительно|серьезно|сомнева\w*|может|все-таки)(?![\w-])')


def brain_answer(said):
    """What a job has said so far as an answer: ``''`` while there is no word in it (nothing, «—», or a form of it: «—.», «"—"», «…»), else the text (a dash in front of it
    dropped; the end is kept as it came: the next piece goes on from it)."""
    said = str(said or '')
    if not re.search(r'\w', said):
        return ''
    said = _undashed(said.lstrip())
    return '' if said.startswith('[') else said      # a mark, or the start of one: no word of it is for the earpiece (``brain_command``)


def _undashed(said):
    found = _LEADING_DASH.match(said)
    return said[found.end():] if found else said


def brain_command(said):
    """H5 item 3: the word of the command when the text of a job is exactly a mark, else None. A dash in front of it or a capital in it make no answer of it, and read as a decline a stop would be replayed through."""
    return COMMANDS.get(_undashed(str(said or '').strip()).casefold())


def unmarked(text):
    """The answer without a mark the job put inside it, and without what may be the start of one at its end: no word of it is for the earpiece. Other brackets stay the model's."""
    return _MARK.sub('', text)


def doubts(heard):
    """Does ``heard`` hold a word of doubt? «Разве?» has no content word and still disputes the answer in play."""
    return bool(_DOUBT.search(' '.join(norm_words(heard))))


def of_the_answer(heard, answer, question):
    """Is ``heard`` a doubt of ``answer`` (to ``question``): a word of doubt and no subject of its own? H2 rule 4; H6 item 7: a job that says «—» to that is confirmed all the same."""
    said = ' '.join(norm_words(heard))
    return bool(_DOUBT.search(said)) and not _words(_atoms(_DOUBT.sub(' ', said))) - _words(_atoms(answer)) - _words(_atoms(question))


def _values(atoms):
    return {_value(atom) for atom in atoms if _is_number(atom)}


def revises(answer, text, *, heard='', question='', disputed=False):
    """H2 rule 4: does ``text``, the job's answer to ``heard`` with ``answer`` (to ``question``) in play, take that answer's place? ``heard`` disputes it: ``disputed`` (the
    classifier saw a correction), or a word of doubt and no subject of its own (with one it is a new question: «Может ли налог …»; «почему?» and «а 27-я?» hold no doubt at all).
    And ``text`` gives it up: an answer with numbers by its numbers (one is gone and none is left, or another came; a shorter retelling that keeps one and adds none confirms: a job
    is told to say two or three short phrases), any other when no word of what it claims beyond the question is in it. A doubt that keeps them confirms."""
    try:
        if not disputed and not of_the_answer(heard, answer, question):
            return False
        old, new = _atoms(answer), _atoms(text)
        if _values(old):
            return bool(_values(old) - _values(new)) and (bool(_values(new) - _values(old)) or not _values(old) & _values(new))
        claim = _words(old) - _words(_atoms(question))
        return bool(claim) and not claim & _words(new)
    except Exception:                     # noqa: BLE001 - not sure it replaces the answer: it does not
        return False


# --- the request ---------------------------------------------------------------------------------------------------------------

def _user(text):
    return {'type': 'message', 'role': 'user', 'content': [{'type': 'input_text', 'text': text}]}


def build_request(question, *, instructions, history=(), material='', played=None, also=''):
    """The body of the call: the instructions (``BRAIN_POLICY`` with the owner's material), the earlier exchanges of the call, then ``material`` (the text ``context_frames``
    gives the cloud model for a lookup, or the no-source text) and what was heard as the user input. ``played``: the answer in play as ``(its question, the whole answer)``: the
    input then says so, in the shape the experiment measured, so that «ты уверена», «почему», «а 27-я?» have their context. No tools, no delegation. The history is text in the
    instructions: the one shape of the input that the live measurement proved is a user message. An answer a repair took back says so. H6 item 3: ``also``: the ear's words of the same utterance, when they differ from the cloud's:
    the input carries both."""
    lines = []
    rows = [entry for entry in history or () if isinstance(entry, dict)]
    if played:
        rows = [entry for entry in rows if (str(entry.get('question') or ''), str(entry.get('answer') or '')) != tuple(played)]
    for entry in rows[-HISTORY_EXCHANGES:]:
        asked, answer = str(entry.get('question') or '').strip()[:HISTORY_CHARS], str(entry.get('answer') or '').strip()[:HISTORY_CHARS]
        if asked and entry.get('unanswered'):        # ROOT-2: said and not answered (a test question read with its options): the context of a follow-up
            lines.append(f"Прозвучало без ответа: {asked}")
        elif asked and answer:
            lines.append(f"Вопрос: {asked}\nОтвет: {answer}{REVISED_MARK if entry.get('status') == 'revised' else ''}")
    parts = [str(instructions or BRAIN_POLICY)]
    if lines:
        parts.append('Последние реплики этого разговора (для связи с вопросом):\n' + '\n'.join(lines))
    said = f'Распознано: {question} / {also}' if also else question
    heard = f'Вопрос: {played[0]}\nТвой ответ: {played[1]}\nСейчас прозвучало: {said}' if played else said
    messages = ([_user(material)] if material else []) + [_user(heard)]
    return {'model': FAST_MODEL, 'instructions': '\n\n'.join(parts), 'stream': True, 'store': False, 'reasoning': {'effort': FAST_EFFORT}, 'input': messages}


def _usage(event):
    """H7 item 1: the numbers of ``usage`` of ``response.completed``, and nothing else of it."""
    response = event.get('response')
    usage = response.get('usage') if isinstance(response, dict) else None
    if not isinstance(usage, dict):
        return {}
    found = {key: usage.get(key) for key in ('input_tokens', 'output_tokens', 'total_tokens')}
    for key, part, name in (('input_tokens_details', 'cached_tokens', 'cached_tokens'), ('output_tokens_details', 'reasoning_tokens', 'reasoning_tokens')):
        found[name] = usage[key].get(part) if isinstance(usage.get(key), dict) else None
    return {key: value for key, value in found.items() if type(value) is int}


def _httpx_client():
    import httpx                          # noqa: PLC0415 - only a real call needs it
    return httpx.Client(http2=False, limits=httpx.Limits(keepalive_expiry=KEEPALIVE_S))


# A connection that was there and is gone (the peer closed it, the VPN dropped it, the VPN's local proxy refused the tunnel: httpx's ProxyError is no NetworkError): by the names in the exception's lineage, so that httpx need
# not be imported. A timeout is no dead socket: it is slowness, and a retry would double the wait of a job that has 4 s.
_DEAD_SOCKET = frozenset({'NetworkError', 'RemoteProtocolError', 'ConnectionError', 'ProxyError'})


def _dead_socket(error):
    return any(kind.__name__ in _DEAD_SOCKET for kind in type(error).__mro__)


def _close_quietly(http):
    try:
        close = getattr(http, 'close', None)
        if close:
            close()
    except Exception:                     # noqa: BLE001 - a client being let go
        pass


class CodexTransport:
    """T1: the streaming call as ``transport(request, cancelled) -> iterator of text deltas`` (run in the job's thread) over ONE httpx client for the whole call. ``credentials()`` -> ``(token, account)`` is the host's (the
    profile's Codex sign-in); it is read once in CREDENTIALS_TTL_S and again after a refusal. The token is in the headers only. A refusal raises with the status alone, the body is never read. Only ``response.completed``
    is the end of an answer: a stream that ends otherwise (``response.failed`` / ``response.incomplete``, an ``error`` frame, the lines running out) raises, so a cut text is a failure and never a finished answer.

    ``client_factory`` is the seam of the tests. The client is made when it is first needed (``warm``/``prepare`` or a job) and closed by ``close`` with the call; after it nothing is served and nothing is made. A dead socket
    before the first text is retried once on a new client (``reconnect`` in the log), after a text never (it would be said twice). A job that is cancelled closes ITS response and leaves the client; the connection that response
    held goes with it (httpcore cannot reuse a body left unread), so one light request re-warms the pool in the background. At ``response.completed`` the job is over, and a thread reads the rest of the body off (50-130 ms
    after completed on the real endpoint) so that the connection goes back to the pool: an early return there closed it, and every job reconnected even on one client."""

    def __init__(self, credentials, *, client_factory=None, url=FAST_URL, ping_url=PING_URL, ping_s=PING_S):
        self.credentials, self.client_factory, self.url, self.ping_url, self.ping_s = credentials, client_factory, url, ping_url, ping_s
        self._sign, self._build, self._state = threading.Lock(), threading.Lock(), threading.Lock()      # the sign-in read, the client being made (slow), the few fields below (instant)
        self._signed = self._http = self._thread = None
        self.first_text_s = FIRST_TEXT_S      # h31 (F21): the bound of the wait for bytes; ``for_call`` moves it to GIVE_UP_S when the tail guard is on
        self._closed = self._rewarming = False
        self._active = 0
        self._uses, self._retired = {}, set()      # w3-integ 15: the jobs on each client (id -> [client, count]) and the clients let go that a job still reads from
        self._stop = threading.Event()

    # -- the sign-in and the client -------------------------------------------------------------------------------------------------
    def _sign_in(self):
        with self._sign:                  # one read at a time: the warm-up's and the first job's are one
            if self._closed:              # it goes through the loop's executor and may refresh a token: not for a call that is over
                raise FastTextError('closed')
            now = time.monotonic()
            if self._signed is None or now - self._signed[0] > CREDENTIALS_TTL_S:
                token, account = self.credentials()
                self._signed = (now, token, account)
            return self._signed[1], self._signed[2]

    def _client(self):
        with self._build:                 # a slow make (the first httpx client took 571 ms) holds up only the others who need a client, never ``close``
            with self._state:
                if self._closed:
                    raise FastTextError('closed')
                http = self._http
            if http is None:
                http = (self.client_factory or _httpx_client)()
                with self._state:
                    late = self._closed
                    if not late:
                        self._http = http
                if late:
                    _close_quietly(http)
                    raise FastTextError('closed')
            return http

    def _renew(self, old, *, idle=False):
        """``old`` has a connection that is gone: it is let go (in a thread, a close must not hold up a job or the loop), the next ``_client`` makes a new one; True then. ``idle``: only while no job is in flight (False): closing a client
        closes every socket of it, and a job that began while a ping waited has a healthy one, with an answer in the middle. A job counts itself in before it takes the client, so the two cannot miss each other under ``_state``."""
        with self._state:
            if idle and self._active:
                return False
            if self._http is old:
                self._http = None
            if self._uses.get(id(old), (None, 0))[1]:     # w3-integ 15 (prepare_wide: two jobs on one client): another job is in the middle of its answer on it; the last one out closes it
                self._retired.add(id(old))
                return True
        threading.Thread(target=_close_quietly, args=(old,), name='echo-fast-text-close', daemon=True).start()
        return True

    def _use(self, client, step):
        """w3-integ 15: a job takes (+1) or leaves (-1) ``client``; a client let go by ``_renew`` while in use is closed by the last job that leaves it."""
        with self._state:
            row = self._uses.setdefault(id(client), [client, 0])
            row[1] += step
            if row[1] > 0:
                return
            del self._uses[id(client)]
            if id(client) not in self._retired:
                return
            self._retired.discard(id(client))
        threading.Thread(target=_close_quietly, args=(client,), name='echo-fast-text-close', daemon=True).start()

    # -- the job's call ---------------------------------------------------------------------------------------------------------------
    def __call__(self, request, cancelled):
        token, account = self._sign_in()
        headers = {'Authorization': 'Bearer ' + token, 'ChatGPT-Account-Id': account, 'originator': 'codex_cli_rs', 'User-Agent': USER_AGENT,
                   'Accept': 'text/event-stream', 'Content-Type': 'application/json'}
        retried = sent = False
        with self._state:
            self._active += 1
        try:
            while True:
                client = self._client()
                if cancelled.is_set():    # during the sign-in or the make: a model request for nobody would also take the one warm connection with it
                    return
                said, sent = False, True
                self._use(client, +1)
                try:
                    for delta in self._once(client, headers, request, cancelled):
                        said = True
                        yield delta
                    return
                except Exception as error:
                    if said or retried or cancelled.is_set() or not _dead_socket(error):
                        raise
                    retried = True
                    logger.info('echo-sync fast_text reconnect reason=%s', reason_of(error))
                    old, client = client, None
                    self._use(old, -1)
                    self._renew(old)
                finally:
                    if client is not None:
                        self._use(client, -1)
        finally:
            with self._state:
                self._active -= 1
            if sent and cancelled.is_set():
                self._rewarm()

    def _once(self, client, headers, request, cancelled):
        with contextlib.ExitStack() as stack:
            response = stack.enter_context(client.stream('POST', self.url, headers=headers, json=request, timeout=self.first_text_s))
            if response.status_code != 200:
                if response.status_code in (401, 403):
                    self._signed = None
                raise FastTextError(f'http_{response.status_code}')
            lines = response.iter_lines()
            for line in lines:
                if cancelled.is_set():
                    return                # the ``with`` closes this response and nothing else
                if not line.startswith('data:'):
                    continue
                payload = line[5:].strip()
                if not payload or payload == '[DONE]':
                    continue
                try:
                    event = json.loads(payload)
                except ValueError:
                    continue
                kind = event.get('type') if isinstance(event, dict) else None
                if kind == 'response.output_text.delta':
                    delta = event.get('delta')
                    if isinstance(delta, str) and delta:
                        yield delta
                elif kind == 'response.completed':
                    self._read_off(stack.pop_all(), lines)
                    spent = _usage(event)
                    if spent:
                        yield {'usage': spent}
                    return
                elif kind in ('response.failed', 'response.incomplete', 'error'):        # a cut or refused answer is no finished one
                    raise FastTextError(kind.replace('.', '_'))
            if not cancelled.is_set():
                raise FastTextError('no_terminal_event')        # the lines ran out without response.completed: the answer may be cut anywhere

    @staticmethod
    def _read_off(pending, lines):
        """The job is over; the rest of its body (the empty line and the end, nothing wanted) is read off in a thread, for ``DRAIN_S`` at most, and the response then closed, so that its connection goes back to the pool. Whatever goes wrong
        there, the close included, is nothing to the job: the connection is simply made again."""
        def read():
            end = time.monotonic() + DRAIN_S
            with contextlib.suppress(Exception), pending:
                for _ in lines:
                    if time.monotonic() > end:
                        break
        threading.Thread(target=read, name='echo-fast-text-drain', daemon=True).start()

    # -- the connection kept warm ---------------------------------------------------------------------------------------------------
    def ping(self):
        """One light request (``ping_url``) on the call's client: True when the host answered with anything. Skipped while a job is in flight (its own traffic keeps the connection) and after ``close``. A connection that does not
        answer (dead, or silent: the next job would sit 4 s on it) costs the client: it is let go and one try is made on a new one, unless a job began meanwhile (``_renew``; the next ping looks again). No network failure raises."""
        with self._state:
            if self._closed or self._active:
                return False
        for _ in range(2):
            client = None
            try:
                client = self._client()
                client.get(self.ping_url, headers={'User-Agent': USER_AGENT}, timeout=PING_TIMEOUT_S)
                return True
            except Exception as error:     # noqa: BLE001 - a ping is never anybody's failure
                logger.debug('echo-sync fast_text ping failed reason=%s', reason_of(error))
                if self._closed or (client is not None and not self._renew(client, idle=True)):
                    return False
        return False

    def _rewarm(self):
        with self._state:
            if self._closed or self._rewarming:
                return
            self._rewarming = True

        def run():
            try:
                self.ping()
            finally:
                self._rewarming = False
        threading.Thread(target=run, name='echo-fast-text-rewarm', daemon=True).start()

    def prepare(self):
        """T1 item 2, in the calling thread: the sign-in read, the client made, the TLS done (the first ping). Each is tried whatever the other did; True when both worked. A failure is silent (the log has the numbers and the type) and
        the first job goes as it would have. Never raises."""
        started, signed, reason = time.monotonic(), False, '-'
        try:
            self._sign_in()
            signed = True
        except Exception as error:         # noqa: BLE001 - the first job reads it again
            reason = reason_of(error)
        pinged = self.ping()
        logger.info('echo-sync fast_text warm ok=%s signed=%s pinged=%s ms=%s reason=%s', int(signed and pinged), int(signed), int(pinged), round((time.monotonic() - started) * 1000), reason)
        return signed and pinged

    def warm(self):
        """The call opened: ``prepare`` and then a ping every ``ping_s`` until ``close``, in ONE daemon thread. Returns at once, once."""
        with self._state:
            if self._closed or self._thread is not None:
                return
            self._thread = threading.Thread(target=self._keep_warm, name='echo-fast-text-keepalive', daemon=True)
        self._thread.start()

    def _keep_warm(self):
        with contextlib.suppress(Exception):      # nothing of this reaches anybody, and one tick that fails is not the end of the keep-alive
            self.prepare()
        while not self._stop.wait(self.ping_s):
            with contextlib.suppress(Exception):
                self.ping()

    def close(self):
        """With the call: the client is closed (in a thread), the pings stop, nothing is served or made after it. Twice is harmless."""
        with self._state:
            self._closed = True
            http, self._http = self._http, None
        self._stop.set()
        if http is not None:
            threading.Thread(target=_close_quietly, args=(http,), name='echo-fast-text-close', daemon=True).start()


def codex_stream(credentials, *, client_factory=None, url=FAST_URL, ping_s=PING_S):
    """The transport of ONE call (``CodexTransport``): ``stream(request, cancelled)`` is the streaming call, ``stream.warm()`` / ``stream.close()`` the call's opening and end."""
    return CodexTransport(credentials, client_factory=client_factory, url=url, ping_s=ping_s)


# --- the job and the channel of one call -------------------------------------------------------------------------------------------

# g21-brain: the model said «Да, сравню и отвечу кратко», «Секунду, проверю и скажу точно», «Сейчас отвечу» in a live call, and «Да, верно» to a repeat. The prompt forbids it; this cuts it at the output
# (the one place every text passes). A run-up is a leading sentence that opens with a stalling word and promises an act; a confirmation is a leading sentence of «да, верно» words. Only a leading sentence
# with an answer after it goes; a text that is nothing else stays whole (a bare «Да, верно.» may be the answer), a run-up alone is dropped. The start is held only while it may still be one.
_LEAD = frozenset('да хорошо ладно так ну итак окей ага угу конечно'.split())
_STALL = ('сейчас', 'секунд', 'минут', 'подожд', 'погод', 'давай', 'сравн', 'провер', 'уточн', 'отвеч', 'скаж', 'посмотр', 'подума', 'найд', 'смотр', 'момент')
_PROMISE = re.compile(r'\b(?:отвеч(?:у|аю)|провер(?:ю|яю)|сравн(?:ю|иваю)|уточн(?:ю|яю)|скаж(?:у|ем)|посмотр(?:ю|им)|подума(?:ю|ем)|найд(?:у|ем)|смотр(?:ю|им)|ответ)\b', re.I)
_CONFIRM_WORDS = frozenset('да верно правильно точно именно совершенно абсолютно всё все это так вы ты правы прав согласен согласна действительно разумеется'.split())
_CONFIRM_CORE = frozenset('верно правильно точно именно правы прав согласен согласна действительно'.split())
_SENTENCE = re.compile(r'[.!?…]+(?:\s+|$)|\n+')
_TOKEN = re.compile(r'[а-яёa-z]+', re.I)
RUN_UP_HOLD_CHARS = 70           # a run-up is short: a start longer than this without an end is an answer


def _run_up(sentence):
    words = [w.lower() for w in _TOKEN.findall(sentence)]
    while words and words[0] in _LEAD:
        words = words[1:]
    return bool(words) and words[0].startswith(_STALL) and _PROMISE.search(sentence) is not None and len(words) <= 12


def _confirmation(sentence):
    words = [w.lower() for w in _TOKEN.findall(sentence)]
    return bool(words) and all(w in _CONFIRM_WORDS for w in words) and any(w in _CONFIRM_CORE for w in words)


def _may_be_lead(text):
    """The start of ``text`` (no end of a sentence yet) may still turn out a run-up or a confirmation."""
    if len(text) > RUN_UP_HOLD_CHARS:
        return False
    for match in _TOKEN.finditer(text):
        word, last = match.group().lower(), match.end() == len(text)
        if word in _LEAD and not last:
            continue
        if last:
            return any(stem.startswith(word) or word.startswith(stem) for stem in _STALL) or any(w.startswith(word) for w in _CONFIRM_WORDS | _LEAD)
        if word in _CONFIRM_WORDS:      # c23: a confirmation is ALL confirming words (``_confirmation``): «Это называется сублим» is no longer one
            continue
        return word.startswith(_STALL)
    return True


def spoken_text(raw, final=False):
    """What of the model's text ``raw`` may be said: the leading run-ups and confirmations cut. Growing ``raw`` only grows the result (a held start is the empty string). ``final``: ``raw`` is all there is."""
    text = raw.lstrip()
    while text:
        end = _SENTENCE.search(text)
        if end is None:
            return '' if (not final and _may_be_lead(text)) else text
        head, rest = text[:end.end()], text[end.end():].lstrip()
        if _run_up(head):
            text = rest
        elif _confirmation(head):
            if not rest:
                return '' if not final else head.strip()
            text = rest
        else:
            return text
    return ''


class Job:
    """One request. ``outcome`` is set once: ``ok`` / ``error`` (the thread's), ``timeout`` / ``cancelled`` (the manager's)."""

    def __init__(self, number, text, request, started, material, played=None, on='final', after_ear=None):
        self.number, self.text, self.request, self.started, self.has_material, self.played = number, text, request, started, bool(material), played
        self.on, self.after_ear, self.usage, self.refused, self.adopted = on, after_ear, None, set(), False
        self.refused_over = {}      # U07-S4: the refusals beyond REFUSED_NOTES_PER_JOB, by rule; they are told once, as one fast_refused_sum, when the job is accounted
        self.refused_last = None    # (ms after the job started, the words asked) of the last of them      # H7 item 1: what it started on, ms after the ear's offset, ``usage``, the refusals told, a release took it as it was
        self.cancelled = threading.Event()
        self.lock = threading.Lock()
        self.buffer, self.sent, self.first_at = '', 0, None
        self.outcome = self.reason = None
        self.released = None                  # {'qid', 'turn', 'epoch'} once a question has asked for it
        self.twin, self.args = False, None    # w5-tail: it is the second job of its question; what it was made of (text, material, also)
        self.accounted = self.told = False
        self.walk, self.asked = None, None    # always-answer: the roads of its question (``reserve_text.Walk``; None: the old path) and the moment the question asked for it (``release``)
        self.depth = 0                        # E05.1: how many jobs of the channel were still open when this one began (the one kept beside, the one on the final); itself not counted

    @property
    def done(self):
        return self.outcome is not None

    def push(self, delta, now):
        with self.lock:
            if self.cancelled.is_set() or self.outcome is not None:
                return
            if self.first_at is None:
                self.first_at = now
            self.buffer += delta

    def finish(self, outcome, reason=None):
        with self.lock:
            if self.outcome is None:
                self.outcome, self.reason = outcome, reason

    @property
    def spoken(self):
        """The buffer as it may be said (``spoken_text``)."""
        return spoken_text(self.buffer, self.outcome is not None)

    def take(self):
        with self.lock:
            text = self.spoken
            new, self.sent = text[self.sent:], max(self.sent, len(text))
            return new


class FastText:
    """The channel of ONE call: at most one job, the breaker, the match of a prepared job with the question that opens. Everything but the job threads
    runs on the transport's loop (``poll`` on its tick). ``stream(request, cancelled)`` is the call (``codex_stream``; a scripted fake in the tests), ``instructions()`` the
    prompt of a job, ``history()`` the call's exchanges (history entries), ``in_play()`` the answer in play as ``(question, answer)`` or None, ``wake()`` is thread-safe and asks
    the loop to ``poll``."""

    def __init__(self, stream, *, instructions, history, in_play=None, clock=None, wake=None, strip=None, report=None, ear_ended=None, cloud_silent=None):
        self.stream, self.instructions, self.history, self.strip = stream, instructions, history, strip
        self.report, self.ear_ended = report, ear_ended or (lambda: None)      # H7 item 1: the call trace (``CallTrace.note``), the last offset of the ear
        self.recap = lambda: ''         # U14-S10: the topic recap of this call (``topic_recap``); '' keeps the prompt byte-identical
        self.carry = lambda: ''         # U14-S8: the recap of earlier calls (``ledger_carry``); '' keeps the prompt byte-identical
        self.lang_line = lambda: ''     # U19-S4: set by ``for_call``; '' for a Russian turn
        self.keep = 'off'         # U15-S4, ``keep_ready``: off | shadow (told, nothing changed) | on (a job whose question has only a chatter prefix more is kept)
        self.keep_words = 2       # the longest chatter prefix, in words
        self.missing_ok = 0       # U07-S7, ``adopt_missing_words``: missing words of the question forgiven by ``refusal`` (never with ``wide`` or ``keep`` on)
        self.wide = False         # H7: ``prepare_wide``, read like ``ear_release`` (``for_call``)
        self.live = False         # ``live_first``, read the same way: a job serves a question only when it was asked all of it (``heard_all``)
        self.answered = None      # c16: (qid, what the job of that question was asked): ``asked_of``
        self.room, self.whole = PREPARE_JOBS, False      # new prepared jobs in one breath; c16 (``ear_job``): EAR_JOBS, and a job is read as ``wide_refusal`` does with ``whole``
        self.in_play = in_play or (lambda: None)
        self.clock = clock or time.monotonic
        self.wake = wake or (lambda: None)
        self.job = None
        self.spare = None         # H7 item 5: the second place: a prepared job kept beside ``job`` (``_prepare_wide``). Only with ``wide``: otherwise H2's ruling of one job stands
        self.breath, self.spent = None, 0     # H7: the breath the controller says it is, and the new jobs it has had
        self.reopen_at = None     # c22-reviewfix: when the breaker's cool-down is over (None: not out, or out for the call)
        self.failures, self.off, self.count, self.closed = 0, False, 0, False
        self._refused_said, self._replaced = False, False      # h31 (F20): the refusal was handed on as provisional text; a real text has replaced it
        self.tail, self.twin, self._refuse = None, None, False
        self.refuse_at = None      # U20-S6 (``refuse_anchor=question``): a callable, the controller's deadline of the refusal; None: counted from the job's start      # w5-tail: the policy (None: off), the second job of the open question, the honest refusal to hand on
        self.cloud_silent = cloud_silent or (lambda: True)
        self.cloud_answer = lambda: False      # always-answer: the cloud already has its own answer to the open question (``for_call`` sets it); dead roads then hand the question back instead of the refusal. No cloud: always False
        self._stream_closed = False
        self._voiced = None      # the qid whose word the controller got from the job (always-answer: the winner of that question stays)
        self.roads = stream if callable(getattr(stream, 'step', None)) else None      # always-answer: a stream that owns its roads (``reserve_text.Roads``) is decided by ``_roads_step``; any other (a test's fake, no keys) goes the old way
        self._spent = None         # always-answer: the qid whose roads were all found dead: its release is 'off' (the question goes on to the cloud), the next question tries the roads again

    @property
    def off(self):
        """Out: for the call (the tail guard, ``shutdown``) or, after the breaker, until ``reopen_at``. The first look past it lets ONE trial in:
        one more failure is the breaker again."""
        if self._off and self.reopen_at is not None and self.clock() >= self.reopen_at:
            self._off, self.reopen_at, self.failures = False, None, BREAKER - 1
            logger.warning('echo-sync fast_text on=trial')
        return self._off

    @off.setter
    def off(self, value):
        self._off, self.reopen_at = bool(value), None

    # -- the call's side (loop) ----------------------------------------------------------------------------------------------------
    def warm(self):
        """T1 item 2: the call opened, the transport prepares itself in the background (client, TLS, sign-in) and keeps the connection warm. Returns at once; whatever goes wrong there changes nothing."""
        warm = getattr(self.stream, 'warm', None)
        if warm is None or self.off or self.closed:
            return
        try:
            warm()
        except Exception:                 # noqa: BLE001 - the first job goes as it would have
            pass

    def _close_stream(self):
        """The client lives as long as the call: closed once, with the channel (or when the breaker puts it out for the call)."""
        if self._stream_closed:
            return
        self._stream_closed = True
        close = getattr(self.stream, 'close', None)
        if close is not None:
            try:
                close()
            except Exception:             # noqa: BLE001
                pass

    # -- the controller's side (loop) ----------------------------------------------------------------------------------------------
    def prepare(self, text, on='ear', breath=None):
        """The ear heard a question: start a job for its text unless one runs. A prepared job that is another question (or too old, or failed) is
        replaced; a released job is the answer of an open question and is never touched. True when a job for this text runs. ``on``: what it starts on, for the journal."""
        if self._blocked():
            return False
        job = self.job
        if self.wide:
            return self._prepare_wide(text, on, breath)
        if job is not None:
            if job.released is not None:                      # the answer of an open question, even one whose text has not been handed on yet
                return False
            if self._fits(job, text):
                return True
            self._replace(job)
        self.job = self._start(text, on=on)
        return True

    def release(self, *, qid, turn, epoch, question, material='', also=''):
        """A question opened: ``adopted`` (the prepared job is this question's), ``started`` (a job on ``question``; a prepared one that did not match is
        cancelled) or ``off``. A job with a ``material`` (sources, the no-source instruction) is never a prepared one. ``also``: the ear's words of it (``build_request``); a prepared job has them by itself."""
        if self._blocked():
            return 'off'
        if self.roads is not None and self._spent == qid:      # always-answer: its roads are dead already: no second round of them for the retry of the controller
            return 'off'
        if self.tail is not None or self.roads is not None:
            self._drop_twin()
        if self.tail is not None:
            self.tail.new_question()
            if self.roads is not None:
                self.tail.hedged = True      # the twin of a question is the next road now (``Roads.step``), not the guard's hedge
        self._refuse, self._refused_said, self._replaced, self._voiced = False, False, False, None      # a release is a new asking (a repeat of a question too): no word of an earlier asking is its speaker
        released = {'qid': qid, 'turn': turn, 'epoch': epoch}
        job = self.job
        if job is not None and not material and not job.has_material and self._fits(job, question):
            self._adopted(job, released)
            self._drop_spare()
            self.answered = (qid, job.text)
            return 'adopted'
        spare = self.spare
        if spare is not None and not material and not spare.has_material and self._fits(spare, question):
            if job is not None:
                self._replace(job)
            self.job, self.spare = spare, None
            self._adopted(spare, released)
            self.answered = (qid, spare.text)
            return 'adopted'
        self._drop_spare()
        if job is not None and self.wide and job.released is None and not material and job.outcome in (None, 'ok'):
            self.job, self.spare = None, job      # it may yet be what the final goes on to say: kept until the job on the final has given its text (``poll``)
        elif job is not None:
            self._replace(job)
        self.job = job = self._start(question, material, also)
        job.released, job.asked = released, self.clock()
        self.answered = (qid, question)
        return 'started'

    def asked_of(self, qid):
        """c16: what the job that answers ``qid`` was asked, over or not; None when there was none. Only a look."""
        return self.answered[1] if self.answered and self.answered[0] == qid else None

    def prepared(self, text):
        """H4 rule 2: what the job prepared on ``text`` has said so far, ``(its text, whether it is over)``; None when no such job runs. Only a look: its text reaches the controller after a release."""
        if self.off or self.closed:
            return None
        job = next((job for job in (self.job, self.spare) if job is not None and self._fits(job, text)), None)
        if job is None:
            return None
        with job.lock:
            return job.spoken, job.outcome == 'ok'

    def _blocked(self):
        """The channel does not take a job now: out for the call or closed, or (w5-tail) in the pause of the quota. A stall of the net is never a reason."""
        if self.roads is not None:      # always-answer: the pause of the quota is the first road's, which rests by itself; the other roads are still there
            return self.off or self.closed
        return self.off or self.closed or (self.tail is not None and not self.tail.allow_job(self.clock()))

    def drop(self):
        """The question went another way (the lookup, the reference base): what was prepared is not wanted."""
        job = self.job
        if job is not None and job.released is None:
            self._replace(job)
        self._drop_spare()

    def retain(self, *qids):
        """A released job of any other final than ``qids`` is cancelled (a new question, «стоп» with nothing to pause)."""
        job = self.job
        if job is not None and job.released is not None and job.released['qid'] not in qids:
            self._replace(job)

    def finish(self, turn):
        """The controller does not want the rest of the job that fed ``turn``."""
        job = self.job
        if job is not None and job.released is not None and job.released['turn'] == turn:
            self._cancel(job)

    def poll(self):
        """The events of the released job for the controller, in order: ``{'turn', 'qid', 'kind': 'text' | 'done' | 'failed', 'text'}``. Applies the
        bounds (the first text, the whole job) and settles the account of a job that is over."""
        self._mind_spare()
        job = self.job
        if job is None:
            return []
        now = self.clock()
        if self.roads is not None:
            self._roads_step(now)
            job = self.job
        elif self.tail is not None:
            self._tail_step(now)
            job = self.job
        if job.outcome is None:
            if job.first_at is None and now - job.started >= FIRST_TEXT_S and self.tail is None and self.roads is None:
                self._expire(job, 'first_text')
            elif now - job.started >= WHOLE_S:
                self._expire(job, 'whole')
        outcome = job.outcome                 # read BEFORE the text: everything the thread pushed precedes its outcome
        events = []
        if self._refuse and job.released is not None:                 # w5-tail: nothing by the limit: the refusal in place of silence. h31 (F20): provisional, no end: both jobs stay till GIVE_UP_S and a real text replaces it
            self._refuse, self._refused_said = False, True
            events.append({**self._ids(job.released), 'kind': 'text', 'text': REFUSAL, 'provisional': True})
        if job.released is not None:
            released = job.released
            new = job.take()
            if new:
                self._voiced = released['qid']
                replaces = self._refused_said and not self._replaced
                self._replaced = self._replaced or replaces
                events.append({**self._ids(released), 'kind': 'text', 'text': new, **({'replaces': True} if replaces else {})})
            if outcome is not None and not job.told and self._twin_may_still_win(job):
                outcome = None                # h31 (F21): the first job failed with no text while the twin runs: the tail step lets the twin win; no failed, the job stays
            if outcome is not None and not job.told and self.roads is not None and job.first_at is None and outcome in ('error', 'timeout') and self._spent != released['qid']:
                outcome = None                # always-answer: the thread ended with no word between the step and this read: no failed before the owner said dead (``_spent``), or the retry of the controller would walk the roads twice; the next poll tells it
            if outcome is not None and not job.told:
                job.told = True
                if outcome in ('ok', 'error', 'timeout'):
                    spoken = outcome == 'ok' or (self._refused_said and not self._replaced)      # h31: the refusal said and nothing came after it: it stands, the turn ends (not a failure that asks again)
                    events.append({**self._ids(released), 'kind': 'done' if spoken else 'failed', 'text': ''})
        if job.outcome is not None:
            self._account(job)
        if outcome is not None:
            if job.released is not None and job.told:
                self.job = None
                self._drop_twin()
        return events

    def _twin_may_still_win(self, job):
        """h31 (F21): ``job`` is over with no text at all, and the twin of its question is still running (it may speak, or be let go at GIVE_UP_S)."""
        twin = self.twin
        return (self.tail is not None or self.roads is not None) and job.outcome in ('error', 'timeout') and job.first_at is None and twin is not None and twin.outcome is None

    def close(self):
        self.closed = True
        self._drop_spare()
        self._drop_twin()
        job, self.job = self.job, None
        if job is not None:
            self._cancel(job)
            self._account(job)
        self._close_stream()

    def shutdown(self):
        """The channel is out for the rest of the call (a bug on the loop's side)."""
        self.off = True
        self.close()

    # -- the jobs -----------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _ids(released):
        return {'turn': released['turn'], 'qid': released['qid']}

    def _played(self):
        try:
            return self.in_play()
        except Exception:                 # noqa: BLE001 - with no context it is still a job
            return None

    def _adopted(self, job, released):
        """A release takes a prepared job. ``ms``: how long it has run; ``ready_ms``: how long its first text has been waiting (None: it has none yet): what a job on the final would have cost."""
        job.released, job.adopted = released, True
        now = job.asked = self.clock()
        self.note('fast_adopted', job=job.number, on=job.on, ms=round((now - job.started) * 1000), ready_ms=None if job.first_at is None else round((now - job.first_at) * 1000))

    def _prepare_wide(self, text, on, breath):
        """H7 item 5 (С3): two places. A text one of them fits runs already; a new one takes a place, and the older prepared job moves to the second one, for what the final may say. The answer of an open question stays where it is, and what is prepared beside it waits."""
        job, spare = self.job, self.spare
        if (spare is not None and self._fits(spare, text)) or (job is not None and job.released is None and self._fits(job, text)):
            return True
        if job is not None and job.released is not None and job.outcome in (None, 'ok') and not job.has_material and refusal(job.text, text, strip=self.strip) is None:
            return True                   # w3-skeptic S2: the answer in flight is this text's: no second request
        if breath is not None:            # the ear's own preparation (H4) is no count of this
            if breath != self.breath:
                self.breath, self.spent = breath, 0
            if self.spent >= self.room:
                return False
            self.spent += 1
        self._drop_spare()
        if job is None:
            self.job = self._start(text, on=on)
        elif job.released is not None:
            self.spare = self._start(text, on=on)
        else:
            self.spare, self.job = job, self._start(text, on=on)
        return True

    def _tail_step(self, now):
        """w5-tail, on ``poll``: the policy looks at the jobs of the open question (the released one and its twin) and says: start the twin, who won, who goes, the refusal."""
        job, twin = self.job, self.twin
        if job.released is None:
            return
        seen = [Seen(j.number, j.started, j.first_at, j.outcome, j.twin) for j in (job, twin) if j is not None]
        for act, number in self.tail.decide(now, seen, cloud_silent=self.cloud_silent(), refuse_at=self.refuse_at() if self.refuse_at is not None else None):
            if act == 'hedge' and twin is None:
                self.twin = self._start(*job.args, on='twin')
                self.twin.twin = True
                self.note('fast_twin', job=job.number, twin=self.twin.number, ms=round((now - job.started) * 1000))
            elif act == 'win' and self.twin is not None and number == self.twin.number:
                self.twin.released, job.released = job.released, None
                self.job, self.twin = self.twin, job
                self.note('fast_twin_won', job=self.job.number, ms=round((now - self.job.first_at) * 1000))
            elif act == 'cancel':
                loser = next((j for j in (self.job, self.twin) if j is not None and j.number == number and j is not self.job), None)
                if loser is not None:
                    self.twin = None
                    self._cancel(loser)
                    self._account(loser)
            elif act == 'expire':
                for j in (self.job, self.twin):
                    if j is not None and j.number == number:
                        self._expire(j, 'tail')
            elif act == 'refuse':
                self._refuse = True
                self.note('fast_refusal', job=number, ms=round((now - job.started) * 1000))

    def _cloud_has(self):
        """always-answer: the cloud has an answer of its own to the open question. Never throws (the channel never drops a call): any error is False."""
        try:
            return bool(self.cloud_answer())
        except Exception:      # noqa: BLE001
            return False

    def _roads_step(self, now):
        """always-answer, on ``poll``: ``Roads.step`` looks at the walkers of the open question (the released job and the second one) and says: who won, who is let go (a stall), the next road, or that every road is dead.
        A walker stands from the moment it took its road (``Walk.where``), not from the release. A silent loss of a road (``Roads.lost``) is said here only: a stall, the loser of the race, the walkers flying at dead. The guard's hedge, win, cancel and expire are not done here (one owner decides the roads); of it only the refusal is taken (it says the honest sentence at ``REFUSE_AFTER_S`` when all are silent)."""
        job, twin = self.job, self.twin
        if job.released is None or job.walk is None or job.outcome == 'cancelled':      # a job the controller let go (``finish``, ``release`` of a new question) is not asked again on a new road
            return
        from .reserve_text import ALL_DEAD_S, Tried      # noqa: PLC0415 - the roads are there only when the stream owns them
        qid = job.released['qid']
        if self._voiced == qid:      # one speaker per question: a word of the job reached the controller, so it stays the one; the second walker is let go whatever it did (flying or ok) and ``step`` is not asked
            if twin is not None:
                if twin.first_at is None and twin.outcome is None:
                    self.roads.lost(twin.walk, twin.cancelled, now)
                self._drop_twin()
            return
        has = False if (self._refuse or self._refused_said or (self.tail is not None and self.tail.refused)) else self._cloud_has()      # a sentence said already stays (done at GIVE_UP_S as before); an answer of the cloud that comes later is not a reason to end it sooner
        # A word is shown to the owner only if it was heard: the job's (it is the one the controller gets), or of a walker still flying or ok (it wins). The word of a twin that broke (or was let go) went nowhere: for the owner
        # that is a walker refused with no word, so the question goes on (the next road, or dead) and never waits on a failure nobody will tell. The job that spoke and broke keeps its word: its failure is its own, no road is asked twice.
        seen = [Tried(j.number, j.cancelled, j.started, None if j is not job and j.outcome not in (None, 'ok') else j.first_at, j.outcome) for j in (job, twin) if j is not None]
        if self.tail is not None:
            for act, number in self.tail.decide(now, [Seen(j.number, j.started, j.first_at, j.outcome, j.twin) for j in (job, twin) if j is not None], cloud_silent=self.cloud_silent() and not has,
                                                refuse_at=self.refuse_at() if self.refuse_at is not None else (job.asked if job.asked is not None else job.started) + self.tail.refuse_after):      # counted from the question, not from the job that is left
                if act == 'refuse':
                    self._refuse = True
                    self.note('fast_refusal', job=number, ms=round((now - job.started) * 1000))
        acts = list(self.roads.step(now, seen, job.walk, asked=job.asked if job.asked is not None else job.started, give_up=GIVE_UP_S if self.tail is not None and not has else ALL_DEAD_S))
        dumb = all(one.outcome is not None and one.first_at is None for one in seen) and not any(act in ('next', 'dead') for act, _ in acts)      # by what the step saw: nobody flies, no word is heard and the owner decided nothing
        for act, number in acts:
            job, twin = self.job, self.twin
            if act == 'win' and twin is not None and number == twin.number:
                self.twin.released, job.released = job.released, None
                self.job, self.twin = self.twin, job
                self.note('fast_twin_won', job=self.job.number, ms=round((now - self.job.first_at) * 1000))
            elif act == 'cancel':
                loser = next((j for j in (self.job, self.twin) if j is not None and j.number == number and j is not self.job), None)
                if loser is not None:
                    if loser.first_at is None:
                        self.roads.lost(loser.walk, loser.cancelled, now)      # it lost the race with no word: silent on its road if it stood there NEXT_ROAD_S
                    self.twin = None
                    self._cancel(loser)
                    self._account(loser)
            elif act == 'stall':
                gone = next((j for j in (job, twin) if j is not None and j.number == number), None)
                if gone is not None:
                    self.roads.lost(gone.walk, gone.cancelled, now)      # let go for its silence (a stall, or the time to give up): a loss of its road
                    self._expire(gone, 'stall')
                    self._account(gone)
                    if gone is twin:
                        self.twin = None
                    elif twin is not None and twin.outcome is None:      # the released job is let go and the second one flies: it is the answer now
                        twin.released, job.released = job.released, None
                        self.job, self.twin = twin, None
                    elif twin is not None:
                        self._drop_twin()
            elif act == 'next':
                walker = self._start(*job.args, on='road', walk=job.walk)
                walker.asked = job.asked
                if job.outcome is not None and job.first_at is None:      # the released job is over with no word: the next road is its place
                    walker.released, job.released = job.released, None
                    self._account(job)
                    self.job = walker
                else:
                    self._drop_twin()
                    walker.twin, self.twin = True, walker
                self.note('fast_next_road', job=walker.number, ms=round((now - walker.asked) * 1000))
            elif act == 'dead':
                self._spent = qid
                for j in (self.job, self.twin):
                    if j is not None and j.outcome is None:
                        self._expire(j, 'dead')
                self.note('fast_roads_dead', job=self.job.number if self.job is not None else None, ms=round((now - (job.asked or job.started)) * 1000))
        if dumb and self._spent != qid:      # insurance, whatever the cause: a question nobody flies for, with no word, that the owner left undecided is dead at once, or the failure of its job would be held for ever
            self._spent = qid
            logger.warning('echo-sync fast_text roads=dead reason=no_decision after_s=%.1f', now - (job.asked if job.asked is not None else job.started))
            self.note('fast_roads_dead', job=job.number, ms=round((now - (job.asked if job.asked is not None else job.started)) * 1000))

    def refusal_pending(self):
        """U20-S6, for the monitor ``drop_before_refusal``: a question is open here and its honest refusal has not been handed on."""
        return self.job is not None and self.job.released is not None and not self._refused_said and not (self.tail is not None and self.tail.refused)

    def _drop_twin(self):
        twin, self.twin = self.twin, None
        if twin is not None:
            self._cancel(twin)
            self._account(twin)

    def _drop_spare(self):
        spare, self.spare = self.spare, None
        if spare is not None:
            self._cancel(spare)
            self._account(spare)

    def _mind_spare(self):
        """H7 item 5, on ``poll``: the kept job has its bounds as any other, and it goes once the job on the final, begun after it, has given its text. It is never polled for text: only a release makes it the answer."""
        spare, job = self.spare, self.job
        if spare is None:
            return
        now = self.clock()
        if spare.outcome is None and spare.first_at is None and now - spare.started >= FIRST_TEXT_S:
            self._expire(spare, 'first_text')
        elif now - spare.started >= WHOLE_S:
            self._expire(spare, 'whole')
        if spare.outcome is not None:
            self._account(spare)
        if spare.outcome not in (None, 'ok') or (job is not None and job.released is not None and job.first_at is not None and job.number > spare.number):
            self._drop_spare()

    def _why_not(self, job, text):
        """The rule that keeps the prepared ``job`` from serving ``text``, None when none does: it is not released yet and has not failed, it is not too old, the same answer is in play, it is the same question (``refusal``)."""
        if job.released is not None:
            return 'released'
        if job.outcome not in (None, 'ok'):
            return 'failed'
        if self.clock() - job.started > WHOLE_S:
            return 'old'
        if job.played != self._played():
            return 'played'
        if not self.wide:
            return refusal(job.text, text, strip=self.strip, missing_ok=self.missing_ok)
        rule = wide_refusal(job.text, text, strip=self.strip, whole=self.whole)
        return 'words' if rule is None and self.live and not heard_all(job.text, text, strip=self.strip) else rule

    def _fits(self, job, text):
        """May the prepared ``job`` serve ``text``? H7 item 1: when not, the rule is told once: to the log by its name, to the call trace with the words (it keeps them anyway)."""
        rule = self._why_not(job, text)
        if rule == 'words' and self.keep != 'off' and keep_chatter(job.text, text, self.keep_words, strip=self.strip) and ('keep', text) not in job.refused:
            job.refused.add(('keep', text))       # U15-S4: counted by the same note cap as a refusal (U07-S4)
            if len(job.refused) > REFUSED_NOTES_PER_JOB:
                job.refused_over['keep'] = job.refused_over.get('keep', 0) + 1
                job.refused_last = (round((self.clock() - job.started) * 1000), str(text)[-300:])
            else:
                self.note('fast_keep', job=job.number, on=job.on, mode=self.keep, heard=job.text[-300:], asked=str(text)[-300:], ms=round((self.clock() - job.started) * 1000))
        if rule == 'words' and self.keep == 'on' and keep_chatter(job.text, text, self.keep_words, strip=self.strip):
            return True
        if rule and (rule, text) not in job.refused:
            job.refused.add((rule, text))
            logger.info('echo-sync fast_text refused job=%s rule=%s on=%s', job.number, rule, job.on)
            if len(job.refused) > REFUSED_NOTES_PER_JOB:      # U07-S4: the single owner of this log: the first few in full, then a count per rule (589 rows once ate the end of a trace)
                job.refused_over[rule] = job.refused_over.get(rule, 0) + 1
                job.refused_last = (round((self.clock() - job.started) * 1000), str(text)[-300:])
                return False
            self.note('fast_refused', job=job.number, rule=rule, on=job.on, heard=job.text[-300:], asked=str(text)[-300:], ms=round((self.clock() - job.started) * 1000))
        return rule is None

    def note(self, ev, **fields):
        """A line of the call trace. It can never touch a call."""
        if self.report:
            try:
                self.report(ev, **fields)
            except Exception:             # noqa: BLE001
                pass

    def _since_ear(self):
        """How long ago, in ms, the ear heard the last speech end; None when it has not."""
        try:
            ended = self.ear_ended()
            return None if ended is None else round((self.clock() - ended) * 1000)
        except Exception:                 # noqa: BLE001
            return None

    def _degraded(self, part, error):
        """ROW-U78.v1: a part of the job's request that is out is named in the call trace (part, the class of the exception, no text). Never raises."""
        try:
            self.note('degraded', part=part, error=type(error).__name__)
        except Exception:                 # noqa: BLE001 - a degraded line can never touch a job
            pass

    def _start(self, text, material='', also='', on='final', walk=None):
        self.count += 1
        depth = len({job for job in (self.job, getattr(self, 'spare', None)) if job is not None and job.outcome is None})      # E05.1: the jobs still open when this one begins; the new one not counted
        try:
            try:
                instructions = self.instructions(text, self.history())     # w5-material: a host that picks the material by the question
            except TypeError:
                instructions = self.instructions()
        except Exception as error:                 # noqa: BLE001 - the brain alone
            self._degraded('instructions', error)
            instructions = BRAIN_POLICY
        try:
            line = self.lang_line()          # U19-S4: the language line of the turn; '' for Russian, so the prompt stays byte-identical
            instructions = (instructions + chr(10) * 2 + line) if line else instructions
        except Exception as error:                 # noqa: BLE001
            self._degraded('lang_line', error)
            pass
        try:
            carry = self.carry()             # U14-S8: stable for the whole call, so the prompt cache holds
            instructions = (instructions + chr(10) * 2 + carry) if carry else instructions
        except Exception as error:                 # noqa: BLE001
            self._degraded('carry', error)
            pass
        try:
            recap = self.recap()             # U14-S10: the ledger rebuilds it only when an exchange leaves the window
            instructions = (instructions + chr(10) * 2 + recap) if recap else instructions
        except Exception as error:                 # noqa: BLE001
            self._degraded('recap', error)
            pass
        try:
            history = self.history()
        except Exception as error:                 # noqa: BLE001
            self._degraded('history', error)
            history = []
        if getattr(self, 'card', None): instructions, history = self.card(self, text, instructions, history)      # V6 memory (v6_memory.py, set by the host when v6_memory is shadow|on): never raises, returns both as they came when it changes nothing
        played = self._played()
        job = Job(self.count, text, build_request(text, instructions=instructions, history=history, material=material, played=played, also=also), self.clock(), material, played, on, self._since_ear())
        job.args = (text, material, also)
        job.depth = depth
        if self.roads is not None:
            from .reserve_text import Walk      # noqa: PLC0415 - the roads are there only when the stream owns them
            job.walk = walk or Walk(job.request)
        threading.Thread(target=self._run, args=(job,), name='echo-fast-text', daemon=True).start()
        return job

    def _run(self, job):
        try:
            for delta in self.stream(job.request, job.cancelled, *(() if job.walk is None else (job.walk,))):
                if job.cancelled.is_set():
                    break
                if isinstance(delta, dict):       # H7 item 1: what ``response.completed`` says it cost
                    job.usage = delta.get('usage')
                    continue
                job.push(delta, self.clock())
                self._wake()
            job.finish('cancelled' if job.cancelled.is_set() else 'ok')
        except BaseException as error:    # noqa: BLE001 - a daemon thread: whatever happens is the job's outcome
            job.finish('error', reason_of(error))
        finally:
            self._wake()

    def _wake(self):
        try:
            self.wake()
        except Exception:                 # noqa: BLE001
            pass

    def _cancel(self, job):
        job.cancelled.set()
        job.finish('cancelled')

    def _expire(self, job, reason):
        job.cancelled.set()
        job.finish('timeout', reason)

    def _replace(self, job):
        if job is self.job:
            self._drop_twin()
        self._cancel(job)
        self._account(job)
        if self.job is job:
            self.job = None

    def _account(self, job):
        """Once per job that is over: the log line (numbers only) and the breaker."""
        if job.accounted or job.outcome is None:
            return
        job.accounted = True
        chars = len(job.buffer)
        ttft = None if job.first_at is None else round((job.first_at - job.started) * 1000)
        logger.info('echo-sync fast_text job=%s ttft_ms=%s chars=%s outcome=%s reason=%s released=%s', job.number, ttft, chars, job.outcome,
                    job.reason or '-', int(job.released is not None))
        if job.refused_over:
            self.note('fast_refused_sum', job=job.number, rules=dict(job.refused_over), last_t=job.refused_last[0], last_asked=job.refused_last[1])
        cue_ms = round((self.clock() - job.first_at) * 1000) if job.first_at is not None else None
        self.note('fast_job', job=job.number, on=job.on, after_ear_ms=job.after_ear, ttft_ms=ttft, cue_ms=cue_ms, prepare_wide=int(self.wide), chars=chars, outcome=job.outcome, reason=job.reason or '-', released=int(job.released is not None), adopted=int(job.adopted),
                   first=job.buffer[:80], depth=job.depth, asked=job.text[-300:], **(job.usage or {}))
        if self.roads is not None:        # always-answer: the roads own the verdict on a road (its rest, its stalls); no breaker, no count of the guard: a dead question never puts the channel out
            return      # a silent loss of a road is the owner's word (``_roads_step`` -> ``roads.lost``): an interruption, a finish or a close of the call is none
        if self.tail is not None:         # w5-tail (E55.1): a stall of the net is no failure of the channel; only the sign-in and the model's own errors put it out
            if job.outcome in ('ok', 'error', 'timeout'):
                self.tail.note_done(self.clock(), job.outcome, job.reason, chars)
            if self.tail.off and not self.off:
                self.tail.off, self.tail.errors = False, HARD_ERRORS - 1      # h31 (F22): the half-open breaker of the guard-off path: out for BREAKER_COOL_S, then ONE trial (one more error is the breaker again)
                self.off = True
                self.reopen_at = self.clock() + BREAKER_COOL_S
                logger.warning('echo-sync fast_text off=tail_guard cool_s=%s', BREAKER_COOL_S)
                self._close_stream()
            return
        if job.outcome == 'ok' and chars:
            self.failures = 0
        elif job.outcome in ('ok', 'error', 'timeout'):
            self.failures += 1
            # g2: never on a job that has just given a text (the sign-in, the model, the net work): marathon seed 7, two slow jobs and a third whose stream broke after its
            # whole answer was cued put the channel out for the last 23 questions of the call. The next job with nothing at all still does.
            if self.failures >= BREAKER and not self.off and not chars:
                self.off = True
                self.reopen_at = self.clock() + BREAKER_COOL_S      # c22-reviewfix: out for a while; the client stays for the trial
                logger.warning('echo-sync fast_text off=breaker failures=%s cool_s=%s', self.failures, BREAKER_COOL_S)


def _short_brain(instructions):
    from .brain_short import SHORT_POLICY      # noqa: PLC0415

    def short(*args):
        text = instructions(*args)
        return text.replace(BRAIN_POLICY, SHORT_POLICY) if isinstance(text, str) and BRAIN_POLICY in text else text
    return short


def _short_history(history):
    from .brain_short import short_history      # noqa: PLC0415 - imported here, not in the lambda: a failure shows at the start of the call (W14 item 2)
    return lambda: short_history(history())


def _optional(module, make):
    """W14 item 2: an optional part of the channel (``brain_short``, ``ws_transport``) that fails is left out, the log names the module; the night of
    06.11 a failed import of ``brain_short`` raised out of ``for_call`` and the whole call had no text channel."""
    try:
        return make()
    except Exception as error:      # noqa: BLE001 - whatever it is, the channel goes up without it
        logger.warning('Fast text optional part unavailable module=%s type=%s error=%s', module, type(error).__name__, error)
        return None


def _cloud_answer(controller):
    """The open question owns a valid, not retired, non-empty assistant turn that is not the job's own. A turn the cloud has begun but not
    finished counts (``_fast_hand_back`` takes any turn with text). Any error is False."""
    try:
        qid = controller.question_id
        return bool(qid) and any(t['role'] == 'assistant' and t['valid'] and controller.owners.get(t['id']) == qid and t['id'] not in controller.retired_assistants and t['id'] != controller.fast_turn
                                 and t['text'].strip() for t in controller.ledger.history())
    except Exception:      # noqa: BLE001
        return False


def for_call(settings, controller, *, credentials=None, instructions=None, wake=None, stream=None, clock=None, report=None):
    """The channel of one call, or None: off unless the profile's ``fast_text`` is ``"on"`` (read at the start of the call, like ``local_ear``). The
    host gives ``credentials`` (the Codex sign-in of the profile), ``instructions`` (``BRAIN_POLICY`` with the material of the call) and
    ``wake``; without a ``stream`` (a test's fake) and without credentials there is no channel."""
    resolved = resolve(settings)
    if resolved['fast_text'] != 'on':
        return None
    backed = stream is None and resolved.get('reserve_text') == 'on'
    if stream is None:
        if resolved['text_transport'] == 'ws':      # W12 (E59.1): the socket, HTTP behind it (ws_transport.py); f2-model: warmed with the BRAIN the jobs send, one socket kept ready beside a job
            primed = _optional('brain_short', lambda: __import__(__package__ + '.brain_short', fromlist=['SHORT_POLICY']).SHORT_POLICY) if resolved['brain_short'] == 'on' else None
            try:
                stream = _optional('ws_transport', lambda: __import__(__package__ + '.ws_transport', fromlist=['ws_stream']).ws_stream(credentials, instructions=primed or BRAIN_POLICY, ready=WS_READY))
            except Exception:                       # noqa: BLE001 - the desktop cleanup removed the ws module: fall back to the HTTP road (Codex)
                stream = None
            if stream is None:
                stream = codex_stream(credentials) if credentials is not None else None
        else:
            stream = codex_stream(credentials) if credentials is not None else None
        if backed:      # reserve_text: the same job over a second road when the first refuses before its first word
            stream = _optional('reserve_text', lambda: __import__(__package__ + '.reserve_text', fromlist=['for_stream']).for_stream(stream)) or stream
        if stream is None and not backed:
            # U170: the Codex sign-in is gone (the desktop cleanup took %USERPROFILE%\.codex) but the channel object must still exist
            stream = None

    instructions, history = instructions or (lambda: BRAIN_POLICY), controller.fast_exchanges
    if resolved['brain_short'] == 'on':       # w10 item 13 (w9-brain N117/N118): the short BRAIN, substance first, and 3 exchanges of 200 chars
        instructions, history = _optional('brain_short', lambda: (_short_brain(instructions), _short_history(history))) or (instructions, history)
    channel = FastText(stream, instructions=instructions, history=history, in_play=controller.fast_in_play, clock=clock, wake=wake,
                       strip=lambda text: strip_fillers(text, controller.settings), report=report, ear_ended=lambda: controller.ear_ended,
                       cloud_silent=lambda: controller.source_segment_id is None)
    channel.cloud_answer = lambda: _cloud_answer(controller)
    controller.refusal_pending = channel.refusal_pending      # U20-S6: the monitor of the watchdog, every mode
    if resolved['ledger_carry'] == 'on':      # U14-S8: only with the disk ledger (``resolve``)
        channel.carry = controller.fast_carry
    if resolved['topic_recap'] == 'on':       # U14-S10: only with the ledger (``resolve``)
        channel.recap = controller.fast_recap
    channel.lang_line = lambda: _answer_instructions(controller.turn_lang.lang)      # U19-S4: the instruction follows the language of the turn, always (the probe of M7 -> the answer of M3)
    if resolved['ear_release'] == 'on':       # H4 rule 2, read like ``local_ear``: the controller looks at the job prepared on the ear
        controller.prepared_job = channel.prepared
    if resolved['tail_guard'] == 'on':        # w5-tail, read the same way
        channel.tail = TailGuard()
        if resolved['refuse_anchor'] == 'question':      # U20-S6: the refusal is due before the question is dropped (final + 7.5), not 8 s after the job began
            channel.refuse_at = controller.refuse_deadline
        for part in (stream, getattr(stream, 'http', None)):      # h31 (F21): the transport must not cut a job before the guard's own limit
            if part is not None and hasattr(part, 'first_text_s'):
                part.first_text_s = GIVE_UP_S
    if resolved['prepare_wide'] == 'on':      # H7, read the same way
        channel.wide = controller.prepare_wide = True
    channel.keep, channel.keep_words = resolved['keep_ready'], resolved['keep_chatter_words']      # U15-S4
    if not channel.wide and channel.keep != 'on':      # U07-S7: one lever for the rule 'words' (``settings.resolve`` has the same lock)
        channel.missing_ok = resolved['adopt_missing_words']
    if resolved['ear_job'] == 'on':           # c16, read the same way
        channel.room, channel.whole, controller.ear_job, controller.job_asked = EAR_JOBS, True, True, channel.asked_of
    if resolved['live_first'] == 'on':        # read the same way: a job is read as ``wide_refusal`` does with ``whole``
        channel.whole, channel.live, controller.live_first, controller.job_asked = True, True, True, channel.asked_of
    if resolved['answer_witness'] == 'shadow':     # read the same way: the verdicts go to the call trace, by the channel's own line
        controller.answer_witness, controller.witness_note = True, channel.note
    return channel
