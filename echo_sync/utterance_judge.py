"""U15: the judge of an utterance. S3: the verdicts of ``fast_text.meaning_guard`` and what a caller does with an unsure one."""
SAME = 'same'              # the two texts say one thing (fillers, garbled endings aside)
DIFFERS = 'differs'        # a number, «не», a unit, a role, the kind of question or an object is another
UNKNOWN = 'unknown'        # one text lacks an atom the other has: it may be a drop of the ear, it may be the meaning
VERDICTS = (SAME, DIFFERS, UNKNOWN)

# What a caller does with UNKNOWN: today's behaviour is kept (nothing is cancelled, nothing is adopted) and the doubt is logged.
UNKNOWN_POLICY = 'keep_and_log'

UNKNOWN_ADDRESSED = 'listen'      # U15-S9: a final that may be read aloud and is not clearly asked is listened to (QUIET, nothing opened); it never answers on a doubt


READ_STOP_SHARE = 0.2      # Fable 10.11 (К13): below this share of function words a long breath is written text read aloud (a task from a sheet: 0.08, 0.14 in the calls), not talk (0.26-0.59 in 36 long remarks of 23 calls)
# The closed class of English function words (articles, prepositions, pronouns, auxiliaries, conjunctions): what ``STOPWORDS`` is for Russian. A grammatical class, not a list of phrases.
EN_FUNCTION_WORDS = frozenset('''a an the and or but so if then than that this these those there here it its is are was were be been being am do does did have has had will would can could
shall should may might must i you he she we they me him her us them my your his our their of in on at to from by with about as for into over under up down out off not no yes
just like okay ok well kind sort really very too also again what which who when where why how'''.split())


def reads_text(text):
    """Is ``text`` written language read aloud: almost no function words among its words? A quantity (``READ_STOP_SHARE``), the same for both languages."""
    from .textutil import STOPWORDS, norm_words
    words = norm_words(text)
    return bool(words) and sum(word in STOPWORDS or word in EN_FUNCTION_WORDS for word in words) < READ_STOP_SHARE * len(words)


def asks_in(part_words, raw):
    """Does this stretch of speech carry an ask feature: a '?', a question word or an imperative of asking? The one feature of 'a question', for the gate of U15-S9 and for the tail of B."""
    from .classifier import IMPERATIVE, QUESTION_WORDS
    return '?' in raw or any(word in QUESTION_WORDS for word in part_words) or bool(IMPERATIVE.search(' '.join(part_words)))


def asks_in_tail(text, tail_words=None):
    """An ask feature in the last ``tail_words`` words of ``text`` (``ASK_TAIL_WORDS`` by default)."""
    from . import settings as cfg
    from .textutil import norm_words
    tail_words = cfg.ASK_TAIL_WORDS if tail_words is None else tail_words
    return asks_in(norm_words(text)[-tail_words:], ' '.join(str(text).split()[-tail_words:]))


def asked_tail(text, tail_words=None):
    """B: the question at the end of a long remark, or ``''``. Where it stands is a COUNT: the last ``tail_words`` words (``ASK_TAIL_WORDS``). In them an ask feature (a question word, an
    imperative of asking) or a sum the code works out (``quick_math``: «семь умножить на восемь» asks no word and is asked all the same). The question is the clause the feature stands in,
    to the end of the remark; a sum, the longest stretch of the tail that is one. No feature in the tail: the remark asks nothing."""
    from . import settings as cfg
    from .quick_math import answer as worked_out
    from .textutil import norm_words
    tail_words = cfg.ASK_TAIL_WORDS if tail_words is None else tail_words
    words = str(text).split()
    base = max(0, len(words) - tail_words)
    start = next((i for i in range(base, len(words)) if worked_out(' '.join(words[i:]))), None)
    if start is None:
        mark = next((i for i in range(base, len(words)) if asks_in(norm_words(words[i]), words[i])), None)
        if mark is None:
            mark = base if asks_in_tail(text, tail_words) else None      # an imperative of asking is a phrase: it stands somewhere in the tail
        if mark is None:
            return ''
        start = mark
        while start > 0 and words[start - 1][-1:] not in ',.;:!?…':start -= 1      # the clause it stands in
    return ' '.join(words[start:])


def not_addressed(text, sources, *, share=None, min_words=None, long_words=None, tail_words=None):
    """U15-S9: ``None`` when ``text`` may be a question, else ``('read', share)`` (most of its significant words are in ``sources``, the cues played lately or
    the listener's earlier words) or ``('long', None)`` (long and nothing in it asks). An ask feature in the last ``tail_words`` words (a question word, an
    imperative of asking, '?') always passes. Quantities only; the thresholds are those of settings."""
    from . import settings as cfg
    from .textutil import STOPWORDS, norm_words, stem
    share = cfg.READ_SHARE if share is None else share
    min_words = cfg.READ_MIN_WORDS if min_words is None else min_words
    long_words = cfg.LONG_READ_WORDS if long_words is None else long_words
    words = norm_words(text)
    if asks_in_tail(text, tail_words):
        return None
    heard = [stem(word) for word in words if word not in STOPWORDS]
    held = {stem(word) for source in sources for word in norm_words(source)}
    if len(heard) >= min_words and held and sum(word in held for word in heard) / len(heard) >= share:
        return 'read', sum(word in held for word in heard) / len(heard)
    if len(words) >= long_words and not asks_in(words, str(text)) and not reads_text(text):      # a sheet read aloud is a task: the job's verdict on it stands
        return 'long', None
    return None


ASK_ANSWER_STEMS, ASK_ANSWER_WORDS = 3, 7      # U35 (a): a long breath with no form is a task when the model's reply is a reply of substance (this many words) that carries this many significant words of it. E72: было 8; факт короткий («Битва при Калке произошла в 1223 году.» — 7 слов, 3 слова вопроса), реплей звонка 10:27 (реплики на 151 и 253 с); порог ответа один, второго нет
ANSWER_STEMS, ANSWER_WORDS = 2, 4              # U117: a remark of somebody else answers the question asked when it is no shorter than this and says this many of the question's own significant words; «хороший вопрос» is a remark about it


def shares(asked, said, *, stems, words):
    """U35 (a) and U117, one count: do ``said`` (at least ``words`` words) and ``asked`` have at least ``stems`` significant words in common? Quantities only. U117 reads it with 'asks nothing itself' (``asks_in``): the narrowest reading,
    an answer that shares nothing with its question («Восемь.», «Да.») is not recognized and a prompt that was not needed is still given."""
    from .textutil import STOPWORDS, norm_words, stem
    heard = norm_words(said or '')
    return len(heard) >= words and len({stem(word) for word in norm_words(asked) if word not in STOPWORDS} & {stem(word) for word in heard if word not in STOPWORDS}) >= stems


# B: the kind of an utterance has ONE owner: the judge (``ControlledMedia._accept_user``), or this module where there is none (the plugin). The engine carries out the verdict it is given.
COMMAND_REASONS = {'ack': 'ack_ru_canonical', 'stop': 'stop_command', 'repeat': 'repeat_command'}      # what the engine wrote of a portion said back, «стоп», «повтори» (classifier.py)


def command_ruling(kind, reason=None, text=None):
    """B: the verdict of a command the controller gives as text (a portion as the listener's confirmation, «стоп», «повтори»), with the reason the classifier gave it. The ONE place that builds a verdict for the controller's
    rules: ``reason`` and ``text`` name the verdict of a rule of the judge (``remark_ruling``, ``answered_elsewhere``)."""
    from .classifier import Decision
    return Decision(kind, reason or COMMAND_REASONS[kind], text, None)


def going_verdict(decision, plan):
    """B: what going on does to the kind (CL2 ruling 4 + amendment A, once written in ``EchoEngine.reply``): ``plan`` is that of ``engine.going_on``."""
    from .classifier import QUESTION, REPEAT, RESUME
    if plan == 'question':
        return decision._replace(kind=QUESTION, reason=decision.reason + ':nothing_to_resume')
    if plan is not None and decision.kind == QUESTION:
        return decision._replace(kind=RESUME, reason='resume_topic')
    if plan == 'restore' and decision.kind == REPEAT:
        return decision._replace(kind=RESUME, reason='resume_abandoned')      # c8b: «повтори» after an abandoned portion
    return decision


def plain_ruling(engine, session_id, text, *, qa=None, settings=None):
    """B: the verdict for a host with no controller (the plugin): the engine's former own reading of the text, the same classifier and the same going on, as the arguments of ``EchoEngine.reply``."""
    from .classifier import analyze
    from .engine import going_on, resume_window
    from .settings import resolve
    state = engine.state(session_id)
    cfg = resolve(settings if settings is not None else engine.settings)
    decision = analyze(str(text or '').strip(), state, engine.qa if qa is None else qa, cfg)
    plan, target = going_on(state, decision, now=engine.clock(), window_s=resume_window(cfg, decision))
    return {'decided': going_verdict(decision, plan), 'going': (plan, target) if plan is not None else None,
            'basis': (state['revision'], None) if state else None}


# U15-S1: the judge of one final in ``ControlledMedia._accept_user``. A pure carrier: the rules (``ControlledMedia._rule_*``) run in the order of
# ``JUDGE_RULES``, each reads and rewrites the context, the last one that spoke wins (today's behaviour). It decides nothing by itself.
from dataclasses import dataclass, field

# U118 ('remark_form'): the forms of a remark about the answer the classifier left silent or took for a plain question; ``remark_form`` is the table the rule ``remark_form`` of the judge reads.
# The order in which the rules run. 'recall' is the hook position of U14-S6 (the first rule); U14-S6 wires it behind ``recall_words``.
JUDGE_RULES = ('recall', 'no_to_the_cue', 'base', 'remark_form', 'long_talk', 'cloud_admitted', 'bank_question', 'dispute_read', 'tempo_help', 'dispute', 'landmark_said',
               'gate_talk', 'read_again', 'question_said_back', 'asked_again_unheard', 'joined_repeat', 'past_the_veto', 'went_to_the_answer',
               'joined_question', 'request_goes_on', 'answered_elsewhere', 'going_on', 'not_addressed')


@dataclass
class AcceptCtx:
    turn: dict
    boundary: str
    tail: bool
    whole: str
    utterance: bool
    admitted: bool
    gated: bool
    tid: object
    text: str
    state: object
    decision: object = None
    pieces: tuple = ()
    disputed: bool = False
    local: object = None                    # U14-S6: the answer a rule already has (the recall's verbatim words), given to ``_open_question``
    cause: object = None                    # X-TURN: why this final is judged (the name the turn record keeps)
    going: object = None                    # B: ``(plan, target)`` of ``engine.going_on`` for the verdict (a feature of the verdict, worked out by ``_rule_going_on``; None: not about going on)
    analyses: int = 0                       # calls of ``analyze`` the judge made for this final
    chain: list = field(default_factory=list)   # the rules that changed the verdict or the text, in the order they did
    steps: list = field(default_factory=list)   # U15-S11: what each of them left behind: (rule, decision, text, turn, state, pieces)

    def spoke(self, rule):
        """A rule changed the verdict (or the text it is made of)."""
        self.chain.append(rule)
        self.steps.append((rule, self.decision, self.text, self.turn, self.state, self.pieces))

    @property
    def rule(self):
        return self.chain[-1] if self.chain else 'base'

    def line(self):
        """The one ``judge`` log line of the final."""
        decision = self.decision
        return 'echo-sync judge tid=%s kind=%s reason=%s rule=%s chain=%s analyses=%s' % (
            self.tid, getattr(decision, 'kind', None), getattr(decision, 'reason', None), self.rule, '>'.join(self.chain) or '-', self.analyses)


def first_match(ctx):
    """U15-S11 (``judge_order``): the ordered rule table, first match by priority: the step of the first rule of ``JUDGE_RULES`` that spoke with a verdict
    (a rule that spoke before the base had run has none: skipped), else ``None`` (the base verdict stands). ``not_addressed`` is no step of the table: it is a terminal veto applied after it."""
    for step in ctx.steps:
        if step[1] is not None and step[0] != 'not_addressed':
            return step
    return None


def diff_hash(rows):
    """U15-S11: the hash that freezes a shadow diff list ``(id, before, after)``; the order of the rows does not matter."""
    import hashlib
    return hashlib.sha1(chr(10).join(sorted('|'.join(map(str, row)) for row in rows)).encode('utf-8')).hexdigest()[:16]


# X-TURN (U15 S5): ONE record per utterance (tid). U14 takes ``final_rev`` from it, U20's OrderLedger takes ``epoch``. It decides nothing by itself.
# The first decision stands: an untyped second one is refused and counted; a typed one is a new ``final_rev`` of the same record.
REVISE_CAUSES = frozenset({'cloud_final', 'early_tail', 'ear_take', 'ear_overruled', 'redo', 'resume', 'local_ear'})   # a later look at the same words, named
RESOLUTION_KEEP = 256


class Resolutions:
    def __init__(self, keep=RESOLUTION_KEEP):
        self.keep = keep
        self.records = {}          # tid -> record, in the order they came
        self.untyped = 0           # second decisions with no named cause

    def resolve(self, tid, *, resolution, cause=None, epoch=None, onset=None, rule=None, reason=None, revision=None, going=None):
        """Record the decision on ``tid``. Returns ``(record, outcome)``; outcome: 'new', 'same' (the very same decision again), 'revised' (typed),
        'untyped' (a second decision with no named cause: refused). B: the record also keeps why (``reason``), the engine revision the verdict was made on (with ``epoch``:
        the key a verdict is checked against) and the plan of going on that goes with it."""
        old = self.records.get(tid)
        if old is None:
            rec = {'tid': tid, 'final_rev': 1, 'resolution': resolution, 'cause': cause, 'void_by': None, 'answered': False, 'epoch': epoch, 'onset': onset, 'rule': rule,
                   'reason': reason, 'revision': revision, 'going': going}
            self.records[tid] = rec
            while len(self.records) > self.keep:
                self.records.pop(next(iter(self.records)))
            return rec, 'new'
        if old['resolution'] == resolution and old['cause'] == cause:
            return old, 'same'
        if cause in REVISE_CAUSES:
            old.update(final_rev=old['final_rev'] + 1, resolution=resolution, cause=cause, rule=rule, reason=reason, revision=revision, going=going)
            if epoch is not None:
                old['epoch'] = epoch
            return old, 'revised'
        self.untyped += 1
        return old, 'untyped'

    def answered(self, epoch):
        """The answer of epoch ``epoch`` has begun to be heard: the questions of that epoch are answered and no later question voids them."""
        for rec in self.records.values():
            if rec['resolution'] == 'question' and rec['epoch'] == epoch:
                rec['answered'] = True

    def void_before(self, tid, epoch):
        """The question ``tid`` opens epoch ``epoch``: it takes the epoch, and every earlier question not yet answered is void by it. Returns the voided tids."""
        mine = self.records.get(tid)
        if mine is not None:
            mine['epoch'] = epoch
        voided = []
        for rec in self.records.values():
            if rec['tid'] != tid and rec['resolution'] == 'question' and rec['void_by'] is None and not rec['answered'] and (rec['epoch'] or 0) < epoch:
                rec['void_by'] = tid
                voided.append(rec['tid'])
        return voided

    def get(self, tid):
        return self.records.get(tid)

    def line(self, rec, outcome):
        return 'echo-sync resolution tid=%s final_rev=%s resolution=%s cause=%s outcome=%s epoch=%s void_by=%s' % (
            rec['tid'], rec['final_rev'], rec['resolution'], rec['cause'], outcome, rec['epoch'], rec['void_by'])


# U118: an objection («но ведь это не так», «ты путаешь»), a clarification («в смысле», «что ты имеешь в виду») and a repeat are three remarks about the answer in play. The classifier tells the plain ones apart; these are the forms
# it left silent or took for a question of its own. Whole-remark forms over normalized words (a stray «не так» inside a longer sentence is no objection). The rule rewrites only QUIET (mismatch_policy_silent) and QUESTION (question_word).
import re as _re
OBJECTION_FORMS = _re.compile(r'(?:(?:но|а|нет)\s+)*(?:(?:ведь|же)\s+)*(?:это|так)\s+(?:совсем\s+|вовсе\s+)?не\s+так|ты\s+(?:что-то\s+|опять\s+|снова\s+)?(?:путаешь|врёшь|врешь|ошибаешься)')
CLARIFICATION_FORMS = _re.compile(r'(?:а\s+)?в\s+смысле|(?:а\s+)?что\s+(?:ты\s+)?(?:имеешь\s+в\s+виду|хочешь\s+сказать)|(?:то\s+есть\s+)?как\s+это\s+понимать|то\s+есть\s+как(?:\s+это)?')
COMPLAINT_FORMS = _re.compile(r'(?:ну\s+)?(?:как\s+же\s+ты\s+надоел|что\s+ты\s+нес[её]шь|что\s+за\s+(?:ерунда|чушь|бред|ахинея)|сколько\s+можно)')      # U108 (5): a complaint with an ask WORD in it and no ask: the plan stands
REMARK_REASONS = {'mismatch_policy_silent', 'question_word', 'not_a_question'}      # the base verdicts a form may rewrite


def remark_form(text):
    """'objection', 'clarification', 'complaint' or None: the whole remark is one of the forms."""
    from .textutil import norm_words
    said = ' '.join(norm_words(text))
    if OBJECTION_FORMS.fullmatch(said):
        return 'objection'
    if COMPLAINT_FORMS.fullmatch(said):
        return 'complaint'
    return 'clarification' if CLARIFICATION_FORMS.fullmatch(said) else None


def remark_ruling(text):
    """U118, U108 (5): the verdict of a remark that is one of the forms (None when it is none): an objection is a correction of the answer, a clarification asks about it, a complaint is no question (the plan begun stays)."""
    from .classifier import CORRECTION, QUESTION, QUIET
    form = remark_form(text)
    if form == 'complaint':
        return command_ruling(QUIET, 'complaint_no_ask')
    return command_ruling(*{'objection': (CORRECTION, 'objection_form'), 'clarification': (QUESTION, 'clarification_request')}[form], text) if form else None
