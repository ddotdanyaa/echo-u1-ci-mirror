"""w5-tail (E61, E55.1): the tail of the model. Pure policy, no network, no threads, no clock of its own: the channel (``fast_text.FastText``) shows the jobs it has and the time, this says what to do.

E61 (hedged request, «The Tail at Scale»; 08_LATENCY_BRAINSTORM С5): 10% of the questions get their first sound after 10 s. A job of the question that has said nothing for ``HEDGE_AFTER_S`` gets a twin with the same request;
the first to speak wins, the other is cancelled; at most ``HEDGE_LIMIT`` twins in one call (a twin is a request the quota pays for).
E55.1: a stall of the network (8-12 s) is no failure of the channel. Only a refusal of the sign-in (401, 403) or three errors of the model itself in a row switch it off; a stall, a timeout, a cut stream
never do: after ``STALLS_QUIET`` of them in a row the twins stop (the quota is not spent on a dead network) until the first text comes; 429 pauses the jobs for ``QUOTA_PAUSE_S``.
Silence is never the end: with no text of any job and none of the cloud ``REFUSE_AFTER_S`` after the job began, one honest refusal (``REFUSAL``) is said; the job gets ``GIVE_UP_S`` and is let go then.
Off by default (``tail_guard``). Numbers of a call only: no word of the dialogue passes here."""
from collections import namedtuple

HEDGE_AFTER_S = 2.0          # the first job silent this long: the twin. W13 item 7: 1.2 s was the median first text (1.1-1.3 s): 23 of 127 twins cancelled, the first token later
HEDGE_LIMIT = 30             # twins in one call: h30: 8% of the jobs of 07.11 died at 4 s (n=136): a limit in questions is a limit the next call passes; STALLS_QUIET keeps a dead net from spending it
GIVE_UP_S = 12.0             # a job without a text is let go (FIRST_TEXT_S=4 killed the answers of the 10-s tail and every stall of the net)
REFUSE_AFTER_S = 8.0         # not later than controlled_media.ANSWER_WAIT_SECONDS (8.0): after that the controller drops the question and the refusal is never said (h31 had 11.0: the apology turned into silence); the refusal stays provisional (F20)
STALLS_QUIET = 3             # stalls in a row after which no twins are started
HARD_ERRORS = 3              # errors of the model in a row that switch the channel off (BREAKER of fast_text)
QUOTA_PAUSE_S = 60.0
REFUSAL = 'Ответа пока нет. Скажи, что сейчас уточнишь.'

Seen = namedtuple('Seen', 'number started first_at outcome twin')      # what the channel shows of a job; ``twin``: it is the second job of its question
_AUTH = ('http_401', 'http_403')
_QUOTA = ('http_429',)
_STALL = ('first_text', 'whole', 'tail', 'no_terminal_event', 'closed', 'ws_timeout', 'ws_off')      # f2-model: the socket's slowness and its move to HTTP are the net's, as ReadTimeout on HTTP
_NET = ('Timeout', 'ConnectError', 'ReadError', 'WriteError', 'RemoteProtocolError', 'NetworkError', 'ProxyError', 'ConnectionError', 'OSError', 'SSLError', 'TLS')


def kind_of(outcome, reason):
    """``ok`` / ``stall`` (the net or the wait: the model is not to blame) / ``quota`` / ``auth`` / ``error`` (the model's own)."""
    if outcome == 'ok':
        return 'ok'
    reason = reason or ''
    if reason in _AUTH:
        return 'auth'
    if reason in _QUOTA:
        return 'quota'
    if outcome == 'timeout' or reason in _STALL or any(mark in reason for mark in _NET):
        return 'stall'
    return 'error'


class TailGuard:
    """One call. ``decide`` is idempotent in the sense that matters: one twin, one winner, one refusal per question (``new_question`` starts the next)."""

    def __init__(self, *, hedge_after=HEDGE_AFTER_S, limit=HEDGE_LIMIT, give_up=GIVE_UP_S, refuse_after=REFUSE_AFTER_S):
        self.hedge_after, self.limit, self.give_up, self.refuse_after = hedge_after, limit, give_up, refuse_after
        self.twins = self.refusals = 0
        self.stalls = self.errors = 0
        self.off, self.pause_until = False, 0.0
        self.new_question()

    def new_question(self):
        self.winner, self.refused, self.cut, self.hedged = None, False, set(), False      # W13 item 7: ``hedged``: one twin per question
        self.stop_heard = False      # E37.1: the ear heard «Стоп.» (act=no, reason=changed_since_onset); no job may sound after it

    # -- the breaker (E55.1) ----------------------------------------------------------------------------------------------------
    def note_done(self, now, outcome, reason=None, chars=0):
        """A job is over (not a cancelled one): the verdict of the channel, ``ok`` / ``stall`` / ``quota`` / ``auth`` / ``error``. Only ``auth`` and a run of ``error`` put the channel out for the call."""
        kind = ('ok' if chars else 'error') if outcome == 'ok' else kind_of(outcome, reason)       # an ending with no text is the model's own failure
        if kind == 'error' and chars:
            kind = 'stall'                # g18 (half_hour seed 21): a stream cut after its text is a cut stream, not the model's error; three of them put a half-hour call out for 20 minutes
        if kind == 'ok':
            self.stalls = self.errors = 0
        elif kind == 'stall':
            self.stalls += 1
        elif kind == 'quota':
            self.pause_until = now + QUOTA_PAUSE_S
        elif kind == 'auth':
            self.off = True
        else:
            self.errors += 1
            self.off = self.off or self.errors >= HARD_ERRORS
        return kind

    def allow_job(self, now):
        """May a job be started now: not out for the call, not in the pause of the quota. A stall never says no.
        E37.1: a stop the ear heard (changed_since_onset) says no too — the answer must not sound after «Стоп.»."""
        return not self.off and not self.stop_heard and now >= self.pause_until

    def allow_twin(self, now):
        return self.allow_job(now) and self.twins < self.limit and self.stalls < STALLS_QUIET

    def note_hearing(self, act=None, reason=None):
        """E37.1: the ear heard a stop (``act='no'``, ``reason='changed_since_onset'``). From then on no job may start or sound."""
        if act == 'no' and reason == 'changed_since_onset':
            self.stop_heard = True

    # -- one question -----------------------------------------------------------------------------------------------------------
    def decide(self, now, jobs, *, cloud_silent=True, refuse_at=None):
        """``jobs``: ``Seen`` of the question's jobs (the first, the twin). Actions, in order: ``('win', n)`` the first text, ``('cancel', n)`` the other job, ``('hedge', n)`` start the twin of job n,
        ``('expire', n)`` let the job go (GIVE_UP_S), ``('refuse', n)`` say ``REFUSAL`` (once; the cloud has said nothing). U20-S6: ``refuse_at`` (a moment of the channel's clock, ``refuse_anchor=question``) replaces the count from the job's start."""
        acts = []
        texted = [job for job in jobs if job.first_at is not None and job.outcome in (None, 'ok')]
        if texted:
            if self.winner is None:
                self.winner = min(texted, key=lambda job: (job.first_at, job.twin)).number       # a tie: the first job
                acts.append(('win', self.winner))
            for job in jobs:
                if job.number != self.winner and job.outcome is None and job.number not in self.cut:
                    self.cut.add(job.number)
                    acts.append(('cancel', job.number))
            return acts
        silent = [job for job in jobs if job.outcome is None]
        first = next((job for job in jobs if not job.twin), None)
        if first is not None and first.outcome is None and not self.hedged and not any(job.twin for job in jobs) and now - first.started >= self.hedge_after and self.allow_twin(now):
            self.twins += 1
            self.hedged = True
            acts.append(('hedge', first.number))
        for job in silent:
            if now - job.started >= self.give_up:
                acts.append(('expire', job.number))
        due = (now >= refuse_at) if refuse_at is not None else (bool(jobs) and now - min(job.started for job in jobs) >= self.refuse_after)
        if jobs and not self.refused and cloud_silent and due:
            self.refused = True
            self.refusals += 1
            acts.append(('refuse', jobs[0].number))
        return acts
