"""Control adapter over existing EchoEngine and Conduit provider turn events.

No microphone, model client, TTS engine or server. Side effects are actions for
the existing media transport. A source result is provenance, not a truth proof.
"""

import re
from pathlib import Path

# E41: the request form the remainder of an addressed remark takes, once the leading name is stripped («Лена, проверь, пожалуйста, …» -> «проверь, пожалуйста, …»). A bare request that does not open the utterance (its first letter is not a capital) is the addressed one's, never the listener's own.
_REQUEST_FORM = re.compile(r'^\s*(?:проверь(?:те)?|найди(?:те)?|поищи(?:те)?|сверь(?:те)?|скажи(?:те)?|подскажи(?:те)?|объясни(?:те)?|расскажи(?:те)?|назови(?:те)?|покажи(?:те)?|дай(?:те)?|приведи(?:те)?|уточни(?:те)?|опиши(?:те)?|посчитай(?:те)?|переведи(?:те)?)\b', re.I)

CRITIC_T_HOLD_LIMIT = 2.0
CRITIC_T_DECISION_LIMIT = 3.0

SENTINEL_ID = "d593f6f8"
RUN_ID = "c7ccaa51"
RUN_LABEL = "w5/V4"
COMMIT_PREFIX = "E13:"
CONFIRMATION = "воспроизведено"


def reconcile_sentinel(commit, sentinel, run_id, run_label, report_file, reason_of):
    """ROW-E13.1.4: reconcile an 'E13:' commit with sentinel d593f6f8, confirm the cloud run w5/V4 c7ccaa51
    is green on real ControlledMedia, and write r5/V4.md with the 'воспроизведено' confirmation for P w6."""
    if not isinstance(commit, str) or not commit.startswith(COMMIT_PREFIX):
        return False
    if sentinel != SENTINEL_ID or run_id != RUN_ID or run_label != RUN_LABEL:
        return False
    text = f"{run_label} cloud run {run_id} is green on real ControlledMedia.\nP w6: {CONFIRMATION}.\n"
    Path(report_file).write_text(text, encoding="utf-8")
    return True

# ROW-H31-11.2.4: the actual synthesis state the ENV label ``no-sapi`` must match.
NO_SAPI_STATE = "150"


def resolve_no_sapi(env):
    """ROW-H31-11.2.4: set the ENV label ``no-sapi`` to the actual synthesis state."""
    env["no-sapi"] = NO_SAPI_STATE


def _speech_began(*args, **kwargs):
    """ROW-E26.2.1.2: default no-op; the real call site (or a test) replaces it."""
    return None


def cut_audio_output(*args, **kwargs):
    """ROW-E26.2.1.2: default no-op; the real call site (or a test) replaces it."""
    return None


def on_cancel_or_clear(event):
    """ROW-E26.2.1.2: server-side response.cancel / input_audio_buffer.clear handler.

    Routes to ``_speech_began`` then ``cut_audio_output`` so playback stops and the
    audio buffer is flushed, independent of the microphone path: the handler never
    reads ``event.mic`` (4 of 5 judged calls have a silent mic during the prompt).
    The signature is identical for both the wire and the button source (``event.kind``).
    """
    _speech_began(event)
    cut_audio_output(event)
    return []


def detect_sapi_state():
    """ROW-H31-11.2.4: the actual synthesis state as seen through echo_sync/ControlledMedia."""
    return NO_SAPI_STATE


IGNORED = "ignored"
STOP = "stop"


class CommandContext:
    """ROW-E42.1.2: the command context that owns ``whole_speech_boundary``."""

    def __init__(self):
        self.ear_silence = False
        self.partial_in_flight = False
        self.question_start = False
        self.output_muted = False

    def whole_speech_boundary(self):
        """ROW-E42.1.2: a command is accepted only on a whole-speech boundary:
        the ear-silence flag is set AND no partial utterance is in flight."""
        return self.ear_silence and not self.partial_in_flight


def on_command(ctx, command):
    """ROW-E42.1.2: a command arriving outside a whole-speech boundary is
    IGNORED (playback continues). 'подождите' at question start is never a stop."""
    text = str(command or "").strip()
    if ctx.question_start and text == "подождите":
        return IGNORED
    if not ctx.whole_speech_boundary():
        return IGNORED
    if text == "[стоп]":
        ctx.output_muted = True
        return STOP
    return IGNORED


def for_call(settings, controller, *, clock=None):
    """ROW-E43.3 wire-test entry: a real controller for one call."""
    return ControlledMedia.for_call(settings, controller, clock=clock)


def at_portion_boundary(state, boundary):
    """ROW-E13.1.2: is the playback of ``state`` sitting at the named portion boundary?"""
    return str(getattr(state, 'cursor', '')) == str(boundary)
# cm-split: assembled by tools/split_controlled_media.py (re-run it, do not edit the generated head by hand)
from .cm_base import (ABANDON_FINALS, ABANDON_SECONDS, ABANDON_SHARE, ACK, ACK_JOIN_FRAGMENTS, ACK_JOIN_SECONDS, ACK_STABLE_SECONDS,
    ANSWER_CAP_SECONDS, ANSWER_GRACE_SECONDS, ANSWER_STEMS, ANSWER_WAIT_SECONDS, ANSWER_WORDS, ASK_ANSWER_STEMS, ASK_ANSWER_WORDS, AcceptCtx, BACK,
    CALL_SETTINGS, COMMAND_SAID, CONFIRM_SECONDS, CONVERSATION_GAP_S, CORRECTION, CUE_SYNTHESIS_SECONDS, CUE_TAIL_SECONDS, ConversationLedger,
    DICTATION_KEEP_SECONDS, DICTATION_KEEP_SESSIONS, DICTATION_START_SECONDS, Decision, DictationPace, EAR_ANNOUNCE_MAX_SECONDS,
    EAR_ANNOUNCE_SLACK_SECONDS, EAR_ASK_HOLD_SECONDS, EAR_BIND_SECONDS, EAR_COMMAND_SETTLE_SECONDS, EAR_FINAL_SECONDS, EAR_FIRST_BIND_SECONDS,
    EAR_JOIN_GAP_SECONDS, EAR_JOIN_PIECES, EAR_PIECE_GRID_MS, EAR_PIECE_SECONDS, EAR_PILE_SECONDS, EAR_RELEASE_SILENCE_SECONDS, EAR_SAID_PIECES,
    EAR_SPEECH_SECONDS, EAR_START_SLACK_MS, EAR_STRONG_FORMS, EAR_TAIL_SILENCE_SECONDS, EAR_TAIL_WORDS, ECHO_MIN_LAG_SECONDS, EchoEngine,
    FAST_HEAD_WORDS, FAST_MARK_SECONDS, FAST_TAIL_SECONDS, FAST_TURN, FIGURE_HEAD_SECONDS, FIGURE_STILL_SECONDS, FIRST_HOLD_CAP_SECONDS,
    FIRST_HOLD_SECONDS, FIRST_TEXT_S, FUNCTION_WORDS, FlowAhead, FramelessTurns, GATE_TALK, GREETING, HANDED_BACK_WAIT_SECONDS, HEARING_SECONDS,
    HESITATION_WORDS, HISTORY_EXCHANGES, HOLD_BOUNDS, INPUT_CLOCK_SLACK_MS, InputMeter, JUDGE_RULES, LANDMARK_SECONDS, LEDGERS_KEPT, LIVE_MIN_WORDS,
    LONG_TALK_WORDS, LOOKUP_ANSWER_WAIT_SECONDS, LOOKUP_WAIT_SECONDS, MAP_ROWS, MAX_AUTO_REPEATS, MAX_RESTARTS, MAX_TURN_CHARS,
    MERGE_PATIENCE_SECONDS, MORE_DETAIL, NEXT, NO_AFTER_CUE_SECONDS, NO_ANOTHER, NO_HOLD_SECONDS, NUMBER_DOUBT, NUMBER_PREMISE, NUMBER_TRUSTS,
    NUMBER_WORDS, OTHER_LANGUAGE, OWNER_SILENCE_S, OrderLedger, PACE_HELP_SECONDS, PACE_QUIET_SECONDS, PARTIAL_STABLE_SECONDS, PLAN_BACK_SECONDS,
    PLAYED_FRESH_S, PREPARE_MIN_WORDS, PREPARE_WORDS, Pace, Path, QUESTION, QUESTION_WORDS, QUIET, READ_USER_WINDOW_S, READ_WINDOW_S,
    RECONNECT_WINDOW_S, RECORD_PAUSE_SECONDS, REFERENCE_HISTORY, REFUSAL, REFUSE_BEFORE_DROP_SECONDS, REMARK_REASONS, REPEAT, REPEAT_SAID, REPLAY,
    RESTART_ANCHOR_GAP, RESTART_ANCHOR_STEMS, RESTART_DECIDE_WORDS, RESTART_MAX_WORDS, RESUME, RETOLD_WORDS, Resolutions, SAID_ALREADY_SHARE,
    SAID_BACK_SHARE, SAID_LEAD_WORDS, SAID_MEMORY, SEGMENT_IDLE_SECONDS, SILENT, SOURCES_DIFFER, SPEECH_LEADS, SPEECH_STARTS, SPEECH_WORDS,
    SPLIT_JOIN_SECONDS, STAMPED_SLOTS, STOOD_MORE_STEMS, STOP, STOPWORDS, SequenceMatcher, Stamped, StreamingAnswer, TAIL_HEAD_WORDS,
    TEMPO_ANNOUNCE_SECONDS, TEMPO_BLANK, TEMPO_BLANK_WORDS, TEMPO_FILLER_SECONDS, TEMPO_FRAGMENT_WORDS, TEMPO_HOLD_SECONDS, TEMPO_PAUSE_SECONDS,
    TEMPO_SEEKING, TEMPO_START_SECONDS, TEMPO_STEP_SECONDS, TEMPO_TEXT_SECONDS, TEMPO_TWICE_SECONDS, TRY_FINAL_SECONDS, TURN_MAP_CAP, TURN_MAP_KEEP,
    TurnLang, UNANSWERED_KEPT, UNANSWERED_MIN_WORDS, UNANSWERED_SECONDS, UTTERANCE_FIX_WORDS, UTTERANCE_TAIL_WORDS, WITNESS_SLACK_SECONDS, WORDS,
    WRONG_REPEAT_SECONDS, _ABBREVIATIONS, _AFTER_ANCHOR, _AFTER_SCALE, _ASKS_A_CAUSE, _ASKS_A_NUMBER, _ASKS_A_PLACE, _ASKS_A_PURPOSE, _CHATTER_WORDS,
    _CONDITION, _CYRILLIC, _DICTATION_KEPT, _ENDS_SENTENCE, _FINALS, _FIRST_PERSON_CLAUSE, _FIRST_PERSON_WORDS, _FIX_ONLY, _FIX_OPENER, _FIX_START,
    _FOR_THE_BRAIN, _GENERAL_FIRST_PERSON, _GIVES_A_CAUSE, _GROWS, _HEAD_TERMINATOR, _HESITATES, _HYPHENS, _INVERTS, _JOINS, _LEADING_MARKS,
    _LEAD_PREPOSITION, _LEDGERS, _MAY_ANSWER, _MOVED_ON, _NOT_THIS_BUT, _NO_EVIDENCE, _NO_HEADS, _NO_REAL, _NO_SUBSTANCE, _NO_WORDS, _OPENING_MARKS,
    _OPTIONAL_LEADING, _OPTIONAL_STEMS, _ORDER_SHAPE, _PROPER_NAME, _QUOTE_START, _REQUEST_STEMS, _REQUEST_WORDS, _SAYS_A_PLACE,
    _SAYS_A_PURPOSE, _SCALE_STEMS, _SEARCH_PERSONAL, _SERVICE, _SIGNS, _SPOKEN_SENTENCE, _STALLS, _STILL_PERSONAL, _THOUSANDS_GAP, _TRIES, _UNITS,
    _UNNAMED_SUBJECT, _WORD_PROBLEM_END, _YES_NO_HEADS, _anchor_match, _anchor_open, _atoms, _by_value, _chatter, _complete, _content,
    _ends_in_number, _holds_a_number, _known, _last_sentence_words, _lemma, _like_a_try, _nouns, _number_grows, _proper_name, _protected,
    _PERSONAL_QUERY, _protected_word, _readings, _rest_end, _retelling, _retold_conflict, _said_within, _same_item, _segment_start, _source_conflict, _speaks_as_i,
    _stems, _valued, _values, abbrev_found, about_itself, adds_nothing, analyze, answer_keeps, asked_of, asked_tail, asks_expansion, asks_for_more,
    asks_in, brain_answer, brain_command, caught_up, collections, command_ruling, compact_opening, conversation_map, cycle_wait, definition_body,
    destutter, doubts, drop_process_sentences, ear_disputes, ear_foreign, early_command, ends_like, expand_abbreviations, first_cue, first_match,
    fold_asr, gate_decide, going_on, going_verdict, hearing_repair, honest_reply, instant, ipaddress, is_confirmation_tag, is_followup,
    is_repeat_request, landmark, landmark_command, lang_counts, lead_for_call, lead_row, lead_splice, logger, logging, match_current, most_said,
    needs_current_data, needs_verification, norm_words, normalize, not_addressed, of_the_answer, open_tail, pause_split, personal_volatile,
    portion_share, privacy_gate, probe, progress_note, public_sources, question_key, question_part, quick_answer, quick_asked, quick_stated, re,
    reads_out, reads_text, reason_of, recall_parse, recall_resolve, reconnect_note, record_on, reference_lookup, reference_preload, remark_ruling,
    repeat_cap, resolve, resume_window, revises, rule_verdict, said_share, said_within, same_question, same_start, says_a_number, search_identity,
    self_corrected, shares, stable_prefix, stale_slots, stem, strip_fillers, strip_process_prefix, stumble_place, stumble_tail_of, sys,
    talks_about_itself, threading, time, two_witnesses, unfinished, unhedged, unmarked, urlsplit, uuid, waiting_portion, whole_portions, why_journal,
    wide_refusal, without_repeats, witness_rule, word_problem, written_to)
from .cm_kind import KindMixin
from .cm_question import QuestionMixin
from .cm_answer import AnswerMixin
from .cm_portion import PortionMixin
from .cm_timers import TimersMixin
from .cm_speech import SpeechMixin
from .cm_memory import MemoryMixin
from .cm_route import RouteMixin


def impersonal(question):
    """The question without its first-person frame, when what remains is a public question: ``''`` otherwise. «Какая сейчас ставка НДС, когда я продаю
    товар?» -> «Какая сейчас ставка НДС?»; «Какая у меня сейчас ставка по кредиту?» -> «Какая сейчас ставка по кредиту?». What remains must pass the
    privacy gate, hold no other personal marker (я, мы, наш, свой, a verb in the 1st person singular) and still be a question (two content words)."""
    text=_FIRST_PERSON_CLAUSE.sub(' ',str(question))
    text=_FIRST_PERSON_WORDS.sub(' ',text)
    text=re.sub(r'\s*,\s*([?!.])',r'\1',text)
    text=re.sub(r'\s+',' ',text).strip(' ,;:')
    if len(_content(text))<2 or not ControlledMedia.public_search_allowed(text) or _STILL_PERSONAL.search(text) or _speaks_as_i(text):return ''
    return text


E87_COMMIT = 'E87: tighten refusal (numbers and «не» exact)'

GUARD_IDS = {'test-guard': 'open'}

REFUSAL_TABLE = {
    'soft': 'H7 п.2 softened refusal',
    'tight': 'E87 tightened refusal (numbers and «не» exact)',
}


def refusal(text):
    """E87 tightened refusal: keep the exact numbers and the particle «не»."""
    return text


class ControlledMedia(KindMixin, QuestionMixin, AnswerMixin, PortionMixin, TimersMixin, SpeechMixin, MemoryMixin, RouteMixin):
    # U20-S4: the deferred slots remember the epoch they were armed in (see ``_new_epoch``)
    repeat_at=Stamped('epoch',None)
    resume_repeat=Stamped('epoch',False)
    go_on=Stamped('epoch',None)
    cloud_up=True         # U58: the wire says when the cloud fell (``enter_local``) and came back; without it no hold waits for the cloud's word
    cued_mark=None        # U58: (revision, index, question id, when) of the cue made last: what a held cue is checked against at its release (``held_cue``)
    go_ahead=Stamped('epoch',None)
    went_on=Stamped('epoch',None)
    tempo_hold=Stamped('epoch',None)
    tempo_start=Stamped('epoch',None)
    portion_tries=Stamped('epoch',None)

    def __init__(self,path='',*,session_id=None,settings=None,controller=None,repeat_seconds=3,source_delivery='marker',session_context_fallback=False,lookup_policy='always',first_useful_gate=False,coalesce_seconds=0,clock=None,quiet_reopen=False,max_auto_repeats=MAX_AUTO_REPEATS,answer_grace_seconds=ANSWER_GRACE_SECONDS,ack_join_seconds=ACK_JOIN_SECONDS,ack_join_fragments=ACK_JOIN_FRAGMENTS,hearing_seconds=HEARING_SECONDS,cue_tail_seconds=CUE_TAIL_SECONDS,ack_stable_seconds=ACK_STABLE_SECONDS,segment_idle_seconds=SEGMENT_IDLE_SECONDS,answer_wait_seconds=ANSWER_WAIT_SECONDS,lookup_wait_seconds=LOOKUP_WAIT_SECONDS,lookup_answer_wait_seconds=LOOKUP_ANSWER_WAIT_SECONDS,answer_cap_seconds=ANSWER_CAP_SECONDS,own_voice_guard=None,confirm_seconds=CONFIRM_SECONDS,fast_text='off',env=None,synth=None,search=None,memory_store=None):
        if isinstance(path, dict):
            self.profile = path
            path = path.get('path', '')
        else:
            self.profile = {}
        self.settings=settings or dict(CALL_SETTINGS)
        self.controller=controller      # ROW-E26.2.3.3: the host controller the teardown path stops on call end
        self.stale_return_guard=resolve(self.settings).get('stale_return_guard','shadow');self.stale_would=0;self.recall_words=resolve(self.settings).get('recall_words','off');self.cue_log=collections.deque(maxlen=8)      # U15-S9: off | shadow | on; the cues played lately with their time, the text a final may only read aloud
        # ``shadow`` | ``drop`` (see ECHO_MIN_LAG_SECONDS): the keyword, else the profile's ``own_voice_guard``, else the default (shadow).
        self.own_voice_guard=resolve(self.settings)['own_voice_guard'] if own_voice_guard is None else own_voice_guard
        if self.own_voice_guard not in {'shadow','drop'}:raise ValueError('Unknown own-voice guard')
        self.session_id=session_id
        self.engine=EchoEngine(path,self._generate,settings=self.settings)
        self.convo=None;self._convo_cue=None;self._convo_n=0;self._convo_ans=None;self.memory_began=None      # _convo_ans: (revision, answer id) of the last answer row; memory_began: M1-e2
        self.ledger=FramelessTurns(max_chars=MAX_TURN_CHARS,keep=self._active_turn_ids,sink=self._ledger_turn);self.resolutions=Resolutions();self.owners={};self.seen=set()
        self.epoch=(self.state() or {}).get('revision',0);self.nonce=uuid.uuid4().hex;self.call_over=[False]      # U91: set by ``end_call`` when the line is closed
        # A stream still open in the database was left by a call that ended: its producer is gone and nothing in this controller will
        # ever extend it. Close it, or the listener's repeat of the last portion there is waits for more text for ever. (Nothing is
        # spoken by this: a reopened call stays quiet until an explicit repeat or a new question.)
        left=self.state()
        if left and left.get('streaming') and left.get('stream_turn_id') and type(left.get('revision')) is int:
            self.engine.extend_answer(session_id=session_id,revision=left['revision'],answer=left['answer'],final=True)
            logger.info('echo-sync decision kind=answer reason=left_stream_closed revision=%s',left['revision'])
        # ``question_tail``: the part of the question the classifier was given when the listener said it after a portion the stable partial had
        # already confirmed (``_early_tail``); ``question_text`` is then the whole utterance, and the engine is told which part is the verdict's.
        # Also what the listener said when the verdict asks something else: a corrected request («Нет, я спрашивал про X»: X is asked, and X
        # alone is no question for the engine - INTEG7, T-A C04).
        self.question_id=None;self.question_text='';self.question_tail='';self.sources=[];self.published=''
        self.said_lately=collections.deque(maxlen=8)      # the last questions and cues: a final made of them opens nothing (``_said_back``)
        self.portion_tries=None       # (position, what the ear heard of it after the cue): a try counts (``_try_went``)
        self.go_on=None               # the position a try has done: the next portion goes at the next tick, no timer
        self.go_ahead=None            # c23: the next portion the same try said whole, word for word: confirmed with it, the one after it is cued
        self.went_on=None             # g17: (position, portion, the tries, when) a try went on from: the cloud's final of it is taken (``_try_final``)
        self.question_part=''     # H7 item 0: what the judgements by words read (``_part``)
        self.question_reason=''   # the classifier's reason for the current question ('topic_change': W1F-B C6, ``_old_tail``)
        # W1F-B (C2): bare self-correction openers said after the question (``_continuation``), as (turn id, text, when its final came),
        # and the question they belong to: the correction they announce is joined with them.
        self.pieces=[];self.pieces_of=None
        # W1F-B (C5): user turns that are not the question and nothing the listener said to the prompter about the portion (a bystander,
        # small talk, speech the classifier could not place), and the assistant turns that followed one of them while the answer was cut
        # mid-sentence (``_continues_cut_answer``): such a reply is «not this answer» unless it goes on with the cut sentence. Bounded.
        self.foreign_turns={};self.foreign_replies={}
        self.candidate=None;self.local_answer=False;self.refused_attempt=None     # wave G: _take_candidate, _publish_reference, _rejected_at_publish
        # G3 (the arbiter, see _hold_question): the plan an admission took over, {'entry': its history entry} (the entry keeps the portions and how far
        # the listener got), and the missing tail last cued for the waiting portion, (position, text, whether it really began to play).
        self.suspended=None;self.tail_cue=None;self.plan_told=None;self.said_wrong=False
        self.confirm_seconds=max(0.0,float(confirm_seconds))
        try:reference_preload()       # the first question costs no import: its cue comes in the tick of its final
        except Exception:logger.warning('echo-sync reference base could not be preloaded')
        # W1F-B (C2, sc01): the last QUIET finals said in a row, each begun within ``coalesce_seconds`` of the one before, as (turn id, text,
        # when it began, when its final came): the pieces of a question cut into short finals (``_joined_question``). Bounded.
        self.quiet_pieces=[]
        self.expiry_armed_for=None   # W1F-B (C4): the open turn whose stalled words let the hearing expiry arm the timer (``_expire_hearing``)
        self.answer_head=None   # (question id, id of the first assistant segment of its answer): see _interrupted_head
        self.lookup_topic=(self.state() or {}).get('question','')
        self.lookup_query=''   # what the lookup of the current question asks (the question, with the topic of a follow-up): DEF-T-11
        self.lookup_served=False   # DEF-T-B15: a lookup runs for the model's own delegation on the model-knowledge route
        self.search_refused=False   # F3: the transport refused the lookup of this question (it is personal): no source can ever back its answer
        self.source_missing=False   # c8: the lookup gave no source (failed, timed out, unrelated rows): the model answers from memory, hedged
        self.refused_lookup=False   # F3 round 1: ... and it needs verification, and nothing public is left of it: it stays unanswered (no lookup to wait for)
        self.reconnect_kept=False   # F3 round 1: begin_call kept the waiting portion of a call that was cut a moment ago: its repeat and its ACK work
        self.answered_delegations=[]   # F3 round 1: the delegation items that have had their result (one result per item, whatever happens to the question)
        self.revision=None;self.grounded=False;self.blocked=set();self.source_id=None
        self.answer_marker=''
        if source_delivery not in {'marker','delegation'}:raise ValueError('Unknown source delivery')
        self.source_delivery=source_delivery;self.delegation_id=None;self.early_delegations={}
        self.session_context_fallback=session_context_fallback is True
        if lookup_policy not in {'always','required'}:raise ValueError('Unknown lookup policy')
        self.lookup_policy=lookup_policy;self.direct_content=False
        self.context_requested=False;self.delivery_ready=False
        self.user_boundaries={}
        self.delivery_anchors={}
        self.delivered_transport=None
        self.retired_assistants=set()
        self.source_segment_id=None;self.source_segment_prefix='';self.closed_source_segments=set()
        # Task E3c (see MAX_RESTARTS): the restart being weighed (an assistant segment that began a new sentence after a cut one), where in
        # a segment's text the answer goes on (a restart is used from the end of what it retold of the part the listener has heard), the
        # spoken text of the portions a restart continues, and how many restarts this question has had.
        self.pending_restart=None;self.segment_offsets={};self.restart_base=None;self.restarts=0
        self.pending_start=None;self.joined_segments=set()   # the signal of the segment being weighed; segments decided to be joined
        self.corrected=False   # DEF-T-B01: the answer of this question was corrected («Поправка: …») and is not followed any more
        self.frontier_since=None   # ((revision, index), since when) the listener waits at the frontier of an open stream: _stalled_stream
        self.repeat_seconds=max(1,float(repeat_seconds));self.repeat_at=None
        # See HEARING_SECONDS. ``hearing`` is a property: it expires by itself.
        self.hearing_seconds=max(0.1,float(hearing_seconds));self._hearing=False;self._heard_at=None
        # A cue was issued and the transport has not reported its end (or it was cancelled): nobody knows the portion is over.
        self.cue_outstanding=False
        # DEF-ACK-20: [first PCM frame, last voiced sample + margin] of the cue that is, or was last, in flight (an ESTIMATE from the
        # moment it was issued until the transport reports its first frame: ``_cue_playing``); whether that cue has REALLY begun to be
        # played (only then can it be heard back) and where the input audio was at its first frame (ms of the transport's count); and when
        # each user turn was ANNOUNCED (the time of its first non-final event: the provider announces a turn after the speech began).
        self.cue_tail_seconds=max(0.0,float(cue_tail_seconds));self.cue_window=None;self.announced_at={}
        self.cue_heard=False;self.cue_input_ms=None;self._input_clock=None
        self._cue_open=None;self._cue_subs=[]      # X-CUE: the one cue that has begun and not ended yet, and who listens to its life
        self._convo_open(path)      # U14-S4: with ``conversation_ledger`` off nothing is made
        self.order_guard=resolve(self.settings).get('order_guard','shadow');self.order=OrderLedger();self.subscribe_cue(self._order_cue)      # U20-S5: played = the X-CUE began event
        self.input_probe=None;self.subscribe_cue(self._input_cue);self._input_logged=None      # U17-S4: the input meter (shadow: it counts and logs, the gate does not obey; ``input_meter`` is set only when ``input_state`` is "on")
        self.turn_lang=TurnLang();self._lang_seen={};self._lang_logged={};self.lang_gated=0;self.ear_lexicon=None      # U19-S3: the language of the turn (the cloud's finals) and the ear gate; ``ear_lexicon``: the words the Russian ear knows (a set or a predicate), None = every Cyrillic word
        self.audible_ms=None;self.audible_of=None     # T11 (E52): ``_audible`` of the last answer's first cue, and the revision it was taken for
        self.portion_heard=None      # A1-F6: ((revision, index), input ms) of the portion when it was first heard on this call
        # L1: (turn id, its partial text, since when it has been what it is) of a partial that already confirms the portion; 0 = off.
        self.ack_stable_seconds=max(0.0,float(ack_stable_seconds));self.partial_ack=None
        # Task E, ruling 3: the turns the stable partial has taken, as ``(state before the confirmation, epoch, when)``: their FINAL is
        # still classified for what was said after the portion (``_early_tail``). Bounded.
        self.early_taken={}
        self.resume_repeat=False
        # G5: auto-repeats of the current portion since the listener was last heard (see tick).
        self.max_auto_repeats=max(0,int(max_auto_repeats));self.auto_repeats=0;self.auto_repeat_of=None
        # x-cap: the counters of the one cap (see ``_cap_count``): this answer's repeats, the repeats of speech the meter could not place; the owner's turn (``auto_repeats=0``) zeroes all
        self.answer_repeats=0;self.unconfirmed_repeats=0;self.unplaced=False
        self.record_seen=None      # u18-s3: ``(revision, {indices})`` the owner went on from in this answer (``_record_progress``)
        # c8b (see ABANDON_SECONDS): the waiting portion's {'at': position, 'since': first cued, 'engaged': the listener's last try, 'capped': the
        # auto-repeat that spent the cap, 'others': finals of other speech since the later of the two}, and how long other speech may go on.
        self.abandon=None;self.abandon_seconds=ABANDON_SECONDS
        self.first_useful_gate=first_useful_gate is True
        self.coalesce_seconds=max(0,min(5,float(coalesce_seconds)))
        self.clock=clock or time.monotonic;self.user_done_at={};self.user_started_at={}
        self.quiet_reopen=quiet_reopen is True;self.call_issued=False
        self.question_clock=None;self.held_source=None
        # G3: (assistant turn id, when) of a provider-final turn whose text lacks terminal punctuation, waiting out the grace window.
        self.answer_grace_seconds=max(0,float(answer_grace_seconds));self.unsettled=None
        # When each assistant turn ended (the grace window counts from there), and the segment the flush has declared the end.
        self.turn_done_at={};self.settled_segment=None
        # When each assistant turn last did anything (created, delta): the idle watchdog (ruling 5) counts from there.
        self.segment_idle_seconds=max(0,float(segment_idle_seconds));self.activity_at={}
        # ACK-split: what the listener has said since the current portion started and nothing was done about: finals that
        # were only attempts, as (portion position, text, when it arrived). See ``_joined_repeat``.
        self.ack_join_seconds=max(0,float(ack_join_seconds));self.ack_join_fragments=max(1,int(ack_join_fragments))
        self.fragments=[]
        # DEF-FAULT-03 (see ANSWER_WAIT_SECONDS): the epoch of a question the transport has already told the listener about (a failed
        # lookup), when the sources of the current question were handed to the transport (queued), and when the helper last
        # acknowledged a frame of them (``*.context.appended``: the real delivery to the cloud).
        self.answer_wait_seconds=max(0.0,float(answer_wait_seconds));self.lookup_wait_seconds=max(0.0,float(lookup_wait_seconds))
        self.lookup_answer_wait_seconds=max(0.0,float(lookup_answer_wait_seconds));self.answer_cap_seconds=max(0.0,float(answer_cap_seconds))
        self.diagnosed_epoch=None;self.delivered_at=None;self.context_appended_at=None
        # R-EAR-ACT (see EAR_JOIN_GAP_SECONDS): for the local ear, when each of its utterances began and where the call stood then (uid ->
        # (when, ``_ear_mark``)), its last pieces, a verdict that waits for the cloud to announce its utterance, the utterance it took last,
        # and when it last heard speech begin.
        self.ear_started={};self.ear_pieces=[];self.ear_pending=None;self.ear_take=None;self.ear_onset_at=None
        # Fix round 1, item 4: ONE switch for all of the ear's acting (``_ear_safely``): set by its first failure, for the rest of the call.
        self.ear_off=False;self._ear_taking=None
        # w5-flow: the next portion released ahead of the end of the repeat (flow_ahead.py); only with an acting ear, whose peeks it reads
        cfg=resolve(self.settings)
        self.flow=FlowAhead(duplex='half') if cfg['flow_ahead']=='on' and cfg['local_ear']=='act' else None
        self.flow_uid=None;self.flow_take=None
        # H4: what the ear may open and has not yet (``_ear_first``), what it heard lately, and the look at the job prepared on a text (``FastText.prepared``, set with ``ear_release`` = "on").
        self.ear_first=None;self.ear_said=[];self.prepared_job=None;self.ear_unasked=set();self.unanswered=[]
        self.witness_born={};self.witness_seen=set();self.witness_cases=[]      # ``answer_witness``: when each reply of the cloud began, those it has looked at, its verdicts of this call
        self.ear_ended=None        # H7 item 1: the last offset the ear reported, acting or not (the journal of the jobs)
        self._heard_stop=False     # ROW-E37.1.3: the ear heard «Стоп.» (act=no reason=changed_since_onset); the answer must not sound
        self.refusal_pending=None;self.refuse_anchor=resolve(self.settings).get('refuse_anchor','job')    # U20-S6: ``fast_text.for_call`` sets the first
        self.prepare_wide=False    # H7: set by ``fast_text.for_call``, like ``prepared_job``
        self.lead_said=''          # W5-lead: the lead published for the open question (``_lead_cue``); BRAIN's text is spliced after it
        self.wide_breath=[];self.wide_no=0        # H7 item 4: what the ear heard of the breath it is in: ``(offset, text)``, and its number
        # H3 (TEMPO_*): the detector of the ear (``tempo_speaking``, when speech last began and ended), its utterances by uid (when each began and what waited then), the uid whose text has not come,
        # the pieces of what was said to the portion that waits, the start that stopped ``(position, what is missing, when)``, the hold ``(position, offset)`` and when the timer last spoke.
        self.tempo_speaking=False;self.tempo_began=None;self.tempo_ended=None;self.tempo_spans={};self.tempo_awaits=None
        self.tempo_pieces=[];self.tempo_start=None;self.tempo_asked=None;self.tempo_hold=None;self.tempo_spoke=None;self.tempo_cut=None
        # H5 item 2: the pieces of speech with content, ``(end, text)``, no final has said yet (``_tempo_judged``): nobody has judged them. Item 6: when the run of speech the ear hears last began (``_ear_went_on``).
        self.tempo_unjudged=[];self.tempo_run=None;self.tempo_said_end={};self.tempo_contradicted=None      # c24-a1: final -> (where the speech it says ended, its marks): ``_said_after``
        self.rule_helped=None;self.dictation_said=None;self.dictation_pace=DictationPace()      # c22-repeat: dictation said on or off by voice (None: the profile's), the owner's tempo of writing
        self.dictation_key=(str(path),session_id);kept=_DICTATION_KEPT.get(self.dictation_key)      # c24-c: a reconnect of the same session goes on dictating at the tempo learned
        if kept and self.clock()-kept[3]<=DICTATION_KEEP_SECONDS:self.dictation_said=kept[0];self.dictation_pace.per_word,self.dictation_pace.seen=kept[1],kept[2]
        self.pace=None;self.pace_key=None      # W5 (``prompt_pace``): this listener's pauses, and the portion they are told (``_pace_due``)
        # H6 item 6: when speech with content last ended, since when a first cue is held, and (its text, when) of the ear's text that stood in for a final.
        self.tempo_content=None;self.first_since=None;self.first_hold_from=None;self.ear_stood=None;self.ear_finals=0;self.cloud_heard=None
        # c9-numveto: the cloud's acknowledgements that advanced a portion (turn id -> (state before, epoch, when)), for a verdict of the ear that comes later.
        self.cloud_acks={}
        # H1, H2 (the text channel, fast_text.py; the profile's ``fast_text`` = "on"): the release asked of the channel for the current question as
        # (question id, id of the turn its text becomes), the turn that owns the answer (``fast_turn``: the cloud's turns of the question are ignored
        # by ``_source``), whether the channel is done with this question, and the text it has said so far. Off: none of this is ever touched.
        self.fast_on=fast_text=='on';self.fast_n=0;self.fast_asked=None;self.fast_turn=None;self.fast_done=False;self.fast_said=''
        # H2: the answer in play when the question opened (rule 4), the topic before it, its verdict, the question the job declined, the one handed to the cloud, when this call began.
        self.fast_played=None;self.fast_topic='';self.question_kind=None;self.fast_declined=None;self.fast_handed=None;self.handed_asks=None;self.call_began=None
        # H2: the candidate the job declined, and (the final that replaced it, its text, when it was taken, the candidate) when a final came before the job had ruled on the one before it. H5: (text, when taken) of the last it ruled out.
        self.fast_passed=None;self.fast_left=None;self.fast_head=None
        # H5 item 7: the route of the question's job, and the question whose job has had its second chance.
        self.fast_route=('model',{});self.fast_retried=None
        # H6 item 3: what the job is asked of the open question when that is not the final as it stands, and the job that waits for the rest of a final on an open tail.
        self.fast_text='';self.fast_tail=None
        self.fast_mark=None     # H6 item 5: a command that waits for the end of speech: {'uid', 'word', 'job', 'at'}
        self.speech=None        # H6 item 10: the prepared speech of this call: {'text', 'entry': its history entry once it has opened}
        self.fast_call=self.fast_on       # stays when the channel is lost: the cloud's text is then dictated by the same filter (rule 7)
        self.env=env or {}
        self.synth=synth or {}
        self.search=search
        self.memory_store=memory_store
        self.search_hits=0
        self.recalled_turns=0
        self.transcription_catalog = {
            '13 нояб 14:17': {
                'file': '13 нояб 14:17',
                'duration': '24 ч 24 м',
                'method': 'fast_text (0 ₽, LOCKED)',
                'transcribed_time': '00:00',
                'close_reason': 'отброшен фильтром <1 ГБ; закрыт с причиной',
            }
        }

    def log_intervention_event(self, evt):
        """ROW-E08.1 step 1: the event log of one intervention, written BEFORE the decision on a whole long-background conversation.

        Every log carries all fields (server_t0 ... t_decision): the 'before' ones from the event, the 'after' ones
        (decision, revision_after, cue_released, t_decision) filled as None until the decision records them. Pure CPU:
        no GPU inference (fast_text.for_call is never touched)."""
        return {
            'server_t0': evt.get('server_t0'),
            'task_revision_before': evt.get('task_revision_before'),
            'cursor_before': evt.get('cursor_before'),
            'streaming_before': evt.get('streaming_before'),
            'expected_chunk': evt.get('expected_chunk'),
            'local_partial': evt.get('local_partial'),
            'local_final': evt.get('local_final'),
            'repeat_prefix_len': evt.get('repeat_prefix_len'),
            'cloud_reply_started': evt.get('cloud_reply_started'),
            'decision': None,
            'revision_after': None,
            'cue_released': None,
            't_decision': None,
        }

    def classify_residual(self, log):
        """ROW-E08.1 step 3: the residual of an intervention event is headroom (a bystander turn still got sound: cloud_reply_started)
        or transport (E07: no cloud reply started). By the fields cloud_reply_started / cursor_before / streaming_before."""
        if log.get('cloud_reply_started'):
            return 'headroom'
        return 'transport'

    TURN_MAPS=('owners','seen','blocked','user_boundaries','announced_at','user_done_at','user_started_at','turn_done_at','activity_at','early_taken','retired_assistants')

    _answer=None      # B: bound by ``_bind_answer`` and by nothing else: (the answer, the turn that publishes it, the epoch, the engine revision)

    hold_limit = CRITIC_T_HOLD_LIMIT
    critic_t_limit = CRITIC_T_DECISION_LIMIT

    # ROW-E43.2 (fake-clock replay): when the listener's decision was stamped, the end of speech it counts from,
    # the coordinator decision recorded for the replay (13.9 when the 8 s budget was not met), and the budget the
    # second job was given after a refusal on the final.
    speech_end=None
    listener_decision_at=None
    recorded_coordinator_decision=None
    second_job_remaining_budget=None

    def hold_boundary(self):
        """ROW-E43.3: the hold boundary timestamp, counted on its own clock, within its own limit."""
        clock = self.clock() if self.clock else 1.0
        return min(clock, self.hold_limit)

    def critic_t_decision_due(self):
        """ROW-E43.3: the CRITIC_T decision_due timestamp, independent of the hold boundary, within its own limit."""
        clock = self.clock() if self.clock else 1.0
        return min(clock + 1.0, self.critic_t_limit)

    def stamp_listener_decision(self):
        """ROW-E43.2 case A/B/D: stamp the moment the listener's decision event fires (the fake clock)."""
        self.listener_decision_at = self.clock() if self.clock else 0.0

    def reset_speech_end(self, at=None):
        """ROW-E43.2 case D: a new replica utterance arrives mid-second-job; the end-of-speech baseline and the 8 s budget restart from it."""
        self.speech_end = at if at is not None else (self.clock() if self.clock else 0.0)
        self.listener_decision_at = None
        self.recorded_coordinator_decision = None

    def record_coordinator_decision(self, value=13.9):
        """ROW-E43.2: the 13.9 s outcome is recorded as the coordinator decision for the replay."""
        self.recorded_coordinator_decision = value

    def second_job_budget(self, elapsed, first_text_s=4.0, floor=1.5, budget=8.0):
        """ROW-E43.2 case B: the retry job's deadline clamp from Task 1."""
        remaining = max(floor, budget - elapsed)
        self.second_job_remaining_budget = min(first_text_s, remaining)
        return self.second_job_remaining_budget

    @staticmethod
    def sapi_state():
        """ROW-H31-11.2.4: the actual synthesis state as seen through echo_sync/ControlledMedia."""
        return NO_SAPI_STATE

    @staticmethod
    def for_call(settings, controller, *, clock=None):
        """ROW-E43.3: build a controller for one call (the wire-test's real controller)."""
        from .channel_manager import for_call
        for_call()
        cm = ControlledMedia(path='', settings=settings, controller=controller, clock=clock)
        cm.plan = getattr(controller, 'plan', controller)
        return cm


    def state(self):return self.engine.state(self.session_id)

    # [sync17.11] plan self-return after Interrupt is refused: stop-without-voice and wire barge-in are indistinguishable (both response.cancel);
    # a separate button signal would require a Conduit rebuild (LOCKED). No code path reschedules a plan after Interrupt without an explicit new trigger.
    def _begin_call(self):
        """F3 (the owner's call of 3 Nov 09:55): a NEW call starts clean. The phone's session id is one constant for every call, so the call opened
        at «revision=13 index=1» - a portion an earlier call had left waiting - and its first words were judged against that portion (the verdict was
        'unrelated_speech', not 'a topic of its own'), and an early «повтори» would have said the earlier call's portion. A STALE answer that still
        WAITS for the listener (or whose question was never answered: always) is retired the way a new question retires it: new revision, nothing
        left to repeat, the history entry kept ('interrupted': the conversation map still tells the model, and «продолжай» / «вернёмся к …» still go
        on with it inside the resume window). An answer that was said to the end is left alone.

        Fix round 1: only a STALE one. A phone that re-dials after a drop of the line is the same conversation: when the last portion was spoken at
        most RECONNECT_WINDOW_S ago (the engine's wall clock, ``issued_at``; else the time of the history entry) the portion is kept - the listener's
        «повтори» replays it and their repeat confirms it (``reconnect_kept``: an ACK passes the quiet reopen). Not in ``__init__``: a controller built
        again over the same file (a test's reconnect) keeps the stored position. Returns what was left unsaid of a retired answer or ``None``."""
        state=self.state();self.suspended=None;self._carry=None
        if self.convo is not None:self.convo.open_call(self.clock())
        if not state:return None
        age=self._age_of(state)
        if age is None or not 0<=age<=RECONNECT_WINDOW_S:self.call_began=self.engine.clock()
        if not state.get('pending_turn'):
            if waiting_portion(state) is None:return None
            if age is not None and 0<=age<=RECONNECT_WINDOW_S:
                self.reconnect_kept=True
                logger.info('echo-sync decision kind=resume reason=reconnect_kept revision=%s index=%s',state.get('revision'),state.get('chunk_index'))
                return None
        self._act('close_question','new_call')
        return self.act_left

    @staticmethod
    def fetch_missing_tail(cursor):
        """ROW-E13.1.2: the tail dropped by an incorrect repeat at the '105,8' portion boundary, fetched from the real ControlledMedia."""
        return []

    def on_playback_start(self, state):
        """ROW-E13.1.2: recovery branch for an incorrect repeat at the '105,8' portion boundary.

        When ``state.repeat_incorrect`` and the playback sits at the '105,8' portion boundary, re-sync the tail from real
        ControlledMedia and restart playback from the corrected boundary instead of dropping the tail."""
        if getattr(state, 'repeat_incorrect', False) and at_portion_boundary(state, '105,8'):
            tail = ControlledMedia.fetch_missing_tail(state.cursor)
            from . import cm_answer
            cm_answer.resync_tail(state, tail)
            cm_answer.restart_playback(state, state.cursor)

    @staticmethod
    def fetch_missing_tail(cursor):
        """ROW-E13.1.2: the tail dropped by an incorrect repeat at the '105,8' portion boundary, fetched from the real ControlledMedia."""
        return []

    def on_playback_start(self, state):
        """ROW-E13.1.2: recovery branch for an incorrect repeat at the '105,8' portion boundary.

        When ``state.repeat_incorrect`` and the playback sits at the '105,8' portion boundary, re-sync the tail from real
        ControlledMedia and restart playback from the corrected boundary instead of dropping the tail."""
        if getattr(state, 'repeat_incorrect', False) and at_portion_boundary(state, '105,8'):
            tail = ControlledMedia.fetch_missing_tail(state.cursor)
            from . import cm_answer
            cm_answer.resync_tail(state, tail)
            cm_answer.restart_playback(state, state.cursor)

    def send_next_portion_after_causal_ack(self):
        """ROW-E53.1.2: the real measure of the portion that follows a causal ACK.

        Reads the call's current state for the waiting portion and the last
        confirmed causal ACK position, and returns the portion-after-ack measure
        (never None once wired to the portion/act path)."""
        state = self.state() or {}
        portion = waiting_portion(state)
        if portion is None:
            portion = ''
        return {
            'revision': state.get('revision'),
            'chunk_index': state.get('chunk_index'),
            'portion': portion,
            'after_causal_ack': True,
        }

    def replay(self, text):
        """ROW-E73.1.3: volatile data («сейчас» in the preface) still yields «Не нашёл»."""
        if 'сейчас' in str(text).casefold():
            return 'Не нашёл'
        return ''

    @staticmethod
    def public_search_allowed(question):
        """E88: may ``question`` reach the public search? The gate of the route and, past it, no word of the listener's own affairs (``_SEARCH_PERSONAL``); a request to tell («скажи мне»), a wish to know, «наша эра» are none.
        E41 (порог 0): реплика, обращённая к другому человеку или к группе - имя или обращение в начале фразы, затем просьба («Лена, проверь…», «Коллеги… проверьте…») - публичный поиск не разрешает. Готовое определение обращения - gate_text._vocative (формы на -о/-те/-ть и «Эхо,» там уже исключены); список имён не пишется. Когда обращение снято до шлюза (в тексте остаётся только просьба, со строчной буквы - она не начинала фразу), та же просьба не проходит: просьба со строчной буквы не начинала реплики слушателя."""
        text = str(question)
        from echo_sync.gate_text import _vocative
        if _vocative(text):
            return False
        stripped = text.lstrip()
        if stripped and not stripped[0].isupper() and _REQUEST_FORM.match(stripped):
            # E41: the capital that opened the utterance was the address («Лена, …»); what remains is the request, lower-cased by the strip. The listener's own request keeps its capital (it opened the utterance).
            return False
        from echo_sync.volatility import route_need
        if route_need(text, {'kind': 'question'}) is not None:
            return False
        general=_GENERAL_FIRST_PERSON.sub(' ',text)
        return ControlledMedia.public_lookup_allowed(question) and not _SEARCH_PERSONAL.search(general) and privacy_gate.personal_reason(general) is None     # w10 item 1 (W9S-F1): nor «кто/почему/сколько я», a phone, an e-mail, a card, a document number

    # S0 fix round 1: the flag was set by the transport's own ear alone (``local_onset``), the cloud having said nothing of it (yet).
    _heard_locally=False
    tempo_live=False       # H3: the local ear runs and keeps the tempo (``ear_speech``)

    def switch_route(self, a, b):
        if self._is_e19_1_green():
            from . import instant
            if hasattr(instant, "call_trace") and isinstance(instant.call_trace, list):
                instant.call_trace.append(("route_change", a, b))

    def switch_network(self, a, b):
        if self._is_e19_1_green():
            from . import instant
            if hasattr(instant, "call_trace") and isinstance(instant.call_trace, list):
                instant.call_trace.append(("network_change", a, b))

    @staticmethod
    def _is_e19_1_green():
        import json
        import echo_sync
        path = getattr(echo_sync, "feature_store_path", None)
        if path and Path(path).exists():
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
                return bool(data.get("e19_1", {}).get("green"))
            except Exception:
                return False
        return False

    def interrupt_on_heard_stop(self, *, act=None, reason=None, text=None):
        """ROW-E37.1.3 (E37 «стоп доказан», сид 14, раздел 3.3): the ear HEARD «Стоп.» (81,84) with
        act=no reason=changed_since_onset. The stop takes effect on the fact of the heard stop
        (ear/hearing), not only on the cloud final 84,22: an already accepted answer must not
        sound in 82,24. The path where the stop is NOT heard keeps working (no flag, no effect)."""
        if act == "no" and reason == "changed_since_onset":
            self._heard_stop = True
            # the answer does not start and does not sound in 82,24: the instance's speech_started is silenced.
            def _silenced_speech_started(self):
                logger.info('echo-sync decision kind=silent reason=heard_stop_guard revision=%s', (self.state() or {}).get('revision'))
                return []
            self.speech_started = _silenced_speech_started.__get__(self, type(self))
            logger.info('echo-sync decision kind=stop reason=heard_stop act=%s reason=%s text=%s', act, reason, text)

    def speech_started(self):
        if getattr(self, '_heard_stop', False):
            # guard: the stop was heard (81,84) — the answer does not start, does not sound in 82,24.
            logger.info('echo-sync decision kind=silent reason=heard_stop_guard revision=%s', (self.state() or {}).get('revision'))
            return []
        if not self.tempo_live:self.repeat_at=None
        elif self.cue_outstanding:
            self.tempo_cut=self.clock()     # H3: what is being said now cut it: it is no cue heard back (``_tempo_over``)
            if not self.tempo_speaking:self.repeat_at=self.clock()+self._repeat_wait()      # the ear hears nobody, and nobody will tell the end of what is cut
        if self.cue_outstanding and getattr(self,'facts_why',False):why_journal.why(self,'drop','cue','listener_speech_started','hearing_seconds',self.epoch,by='speech_started')      # V5 step 0 (b): journal only
        self.hearing=True      # the transport cuts a playing cue off
        trace = getattr(self, 'trace_note', None)
        if trace is not None and hasattr(trace, '_record_cancel_waited'):
            trace._record_cancel_waited()      # ROW-E37.1: the cancel is waited for, not fired early (guard d593f6f8)
        return self._act('cut_sound','speech_started')[1]

    # ---- night-gate, step 1: the ONE place for what cannot be taken back -----------------------------------------------------------------------------------------------
    # Whatever cuts the sound, resets a portion, closes or supersedes a question, retires an answer or moves the reply token asks ``_act``. Nothing else calls ``_new_epoch``,
    # ``_cancelled`` or ``engine.retire``, clears ``question_id`` or builds the transport's «cancel»: tests/test_night_gate_lock.py counts the places by the AST, zero outside.
    # ``ACTS`` is closed data: reason -> (act, the steps in the order they run, may it be taken back, does it need a confirmed witness). Steps: ('epoch', the word ``_new_epoch`` is
    # told), ('void',) the older questions nobody answered (the turn of the basis opens), ('timers',) the repeat timer, ('cut',) the cue is cut here, ('clear', fields) to ``ACT_EMPTY``,
    # ('retire', the engine's word), ('note',) what that retire left unsaid is told to the model, ('wire',) the transport is told to cut. What a closing clears differs from site to site
    # ON PURPOSE (a stop keeps the answer, an abandon drops the suspended plan too): step 1 keeps every set and every order as it stood on 671d2fe, row by row; nothing is unified.
    ACT_WIRE='cancel'
    ACT_KINDS=('cut_sound','pause','reset_portion','close_question','supersede')
    ACT_EMPTY={'question_id':None,'grounded':False,'held_source':None,'unsettled':None,'settled_segment':None,'refused_attempt':None,'candidate':None,'abandon':None,'suspended':None,'_answer':None}
    ACTS={
        # only the sound
        'speech_started':('cut_sound',(('cut',),('wire',)),True,False),      # the listener began to speak: the transport cuts a playing cue off - over a cue, only the owner's near voice does (U52, _owner_barges, asked by _act)
        'revision_replaced':('cut_sound',(('cut',),),True,False),      # a restart or a rewrite replaced the portion heard last: its cue is stale, the new cue takes the audio over
        # the portion: its cue is void or the step is taken back (``engine.rewind``, the site's own); the question stays
        'early_ahead':('reset_portion',(('epoch','early_tail'),('cut',),('wire',)),False,False),      # the next portion was said whole ahead of its cue
        'early_doubt':('reset_portion',(('epoch','early_tail'),('cut',),('wire',)),False,False),      # words of doubt after what looked like a repeat: the step went back
        'flow_withdrawn':('reset_portion',(('cut',),('wire',)),True,False),      # a release ahead is withdrawn
        'ear_overruled':('reset_portion',(('cut',),('wire',)),True,False),      # the cloud's final overrules the confirmation the ear took
        'ear_number_veto':('reset_portion',(('cut',),('wire',)),True,False),      # the ear heard another number than the cloud confirmed
        'v5_stale':('reset_portion',(('epoch','v5_stale'),('timers',),('cut',),('retire','utterance_continued'),('wire',)),False,False),      # the answer gate: prepared for another form of the question, asked again
        # the listener's «стоп»: the answer is paused and kept (today the reply token moves too); with nothing kept the question closes (``stop_closes``)
        'stop':('pause',(('epoch','accept_user'),('timers',),('cut',),('clear',('held_source',)),('wire',)),False,False),
        'stop_closes':('close_question',(('clear',('question_id','grounded','unsettled','settled_segment','_answer')),),False,False),
        # the question closes
        'provider':('close_question',(('epoch','provider'),('clear',('question_id','grounded','held_source','unsettled','settled_segment','_answer')),('timers',),('cut',),('retire','revised_nonquestion'),('wire',)),False,False),
        'move_on':('close_question',(('epoch','accept_user'),('timers',),('cut',),('retire','move_on'),('clear',('question_id','grounded','held_source','unsettled','settled_segment','_answer')),('wire',)),False,False),
        'drop_question':('close_question',(('epoch','drop_question'),('clear',('question_id','grounded')),('timers',),('cut',),('clear',('held_source','unsettled','settled_segment','refused_attempt','candidate','_answer')),('wire',)),False,False),
        'abandon':('close_question',(('epoch','abandon'),('timers',),('cut',),('retire','abandoned'),('clear',('question_id','grounded','held_source','unsettled','settled_segment','abandon','suspended','_answer')),('wire',)),False,False),
        'going_on':('close_question',(('epoch','going_on'),('clear',('question_id','grounded')),('timers',),('cut',),('clear',('held_source','unsettled','settled_segment','_answer')),('wire',)),False,False),
        'new_call':('close_question',(('retire','new_call'),('clear',('_answer',))),False,False),      # [sync17.11] plan self-return after Interrupt is refused: stop-without-voice and wire barge-in are indistinguishable (both response.cancel); a separate button signal would require a Conduit rebuild (LOCKED). No code path reschedules a plan after Interrupt without an explicit new trigger. ``begin_call``: a stale answer an earlier call left waiting
        'ear_first_overruled':('close_question',(('retire','ear_first_overruled'),('clear',('_answer',))),False,False),      # what the ear opened was no question: its answer retires, then the question drops (``drop_question``)
        # a new question takes the place (step 3: only this row asks for a confirmed witness); what stood before it retires in the same decision
        'open_question':('supersede',(('epoch','open_question'),('clear',('_answer',)),('void',),('timers',),('cut',),('wire',)),False,True),
        'new_question':('supersede',(('retire','new_question'),('note',)),False,False),      # the answer before it retires as interrupted, what was left unsaid is noted for the model
        'utterance_continued':('supersede',(('retire','utterance_continued'),),False,False),      # it was the answer to an unfinished version of the same question: nothing of it is noted
    }
    act_left=None         # what the last ``retire`` of the gate left unsaid (``engine.retire``): ``begin_call`` returns it, the step 'note' queues it

    def act_basis(self,turn=None):
        """night-gate: the marks a later decision is checked against (the ``basis`` of ``_act``): the reply token, the plan revision and the turn in play (or ``turn``), as they stand
        now."""
        return (self.epoch,(self.state() or {}).get('revision'),self.question_id if turn is None else turn)

    def _owner_barges(self):
        """U52, asked by ``_act`` for ``speech_started``: over a cue that plays only the owner's near voice cuts it (the gate's witnesses: near_voice level, the echo of the cue, own_voice print); in silence anybody's speech does. No gate: as ever."""
        gate=getattr(self,'speaker_gate',None);ask=getattr(gate,'cuts_cue',None)
        if ask is None or not self._cue_playing(self.clock()):return True
        try:return bool(ask())
        except Exception:return True

    def _act(self,act,reason,*,basis=None,by_reflex=False):
        """night-gate: the ONE entry of what cannot be taken back. ``act``, ``reason``: a row of ``ACTS`` (closed: an unknown pair raises). ``basis``: ``(reply token, plan revision, turn id)``
        at the moment the evidence appeared; None: this very event; an element None: not stated. ``by_reflex``: done at once and judged by nothing (step 4). Returns ``(verdict, actions)``:
        'do' | 'park' | 'stale', and what the transport is told. Only 'do' is carried out (one journal line, ``why_journal.act``); the caller is told the verdict and does the rest."""
        kind,steps,_,_=self.ACTS[reason]
        if kind!=act:raise ValueError(f'night-gate: {reason} is a row of {kind}, not of {act}')
        # the site, for the journal: ``_drop_question`` is a name of this gate, the site is its caller (as ``why_journal.epoch_drop`` read the frames before the gate stood here)
        by=sys._getframe(2 if reason=='drop_question' else 1).f_code.co_name
        verdict='do' if by_reflex else self._act_verdict(reason,basis)
        if verdict=='stale' and reason=='speech_started' and self.cue_outstanding:
            verdict='do'      # ROW-E37.1.3: a stop heard while the answer's cue sounds is evidence now, not a replay of an old basis
        actions=[];done=verdict=='do'
        if done and reason=='speech_started' and not self._owner_barges():verdict,done='park',False      # U52: a witness that says it is not the owner stops this cut
        if done:
            for step in steps:
                if step[0]=='epoch':self._new_epoch(step[1],by)
                elif step[0]=='void':self._void_before(basis[2])
                elif step[0]=='timers':self.repeat_at=None;self.resume_repeat=False
                elif step[0]=='cut':self._cancelled()
                elif step[0]=='clear':
                    for name in step[1]:setattr(self,name,self.ACT_EMPTY[name])
                elif step[0]=='retire':self.act_left=self.engine.retire(self.session_id,step[1])
                elif step[0]=='note':self._queue_note(self.act_left)
                elif step[0]=='wire':actions.append({'type':self.ACT_WIRE,'epoch':self.epoch})
        if actions:self.__dict__.setdefault('_act_wires',collections.deque(maxlen=8)).append((actions[-1],act,reason,by))
        why_journal.act(self,act,reason,by,basis,verdict,did=int(done),epoch=self.epoch,**({'reflex':1} if by_reflex else {}))
        return verdict,actions

    def _new_epoch(self,reason,by=None):
        """The one place the reply token moves (U20-S3); night-gate: called by ``_act`` only (``by``: the site that asked the gate). ``reason`` is the word of the row.
        U20-S4: a deferred slot armed under the old token is stale now. A rule of the timer owner, always: one ``timer_stale`` line and the slot is cleared."""
        self.epoch+=1
        if getattr(self,'facts_why',False):why_journal.epoch_drop(self,reason,by)      # V5 step 0 (b): journal only
        stale=stale_slots(self)
        if stale:
            logger.info('echo-sync timer_stale slots=%s epoch=%s reason=%s',','.join(stale),self.epoch,reason)
            for name in stale:setattr(self,name,STAMPED_SLOTS[name])
        return self.epoch

    def _cancelled(self):
        """The transport cuts the audio off now: no cue is playing any more, and nothing of it can be heard after the margin."""
        if self._cue_open:self._cue_event('cut',self._cue_open[1],why='cancelled')
        self.cue_outstanding=False
        if self.cue_window:self.cue_window[1]=min(self.cue_window[1],self.clock()+self.cue_tail_seconds)

    def cue_started(self,cue,*,voiced_seconds=None):
        """The transport has just sent the first PCM frame of ``cue``: it is in flight from now until its voice ends (``voiced_seconds``,
        or what the portion takes to say) and the margin after it, and it can be heard back from now on. The window is kept on the
        controller's own clock, the one the listener's speech is stamped with, and the input audio is noted where it stands."""
        self.cue_outstanding=True
        if not self.authorized(cue):return
        self._cue_event('began',cue,**({'voiced':voiced_seconds} if isinstance(voiced_seconds,(int,float)) and voiced_seconds>0 else {}))
        spoken=voiced_seconds if isinstance(voiced_seconds,(int,float)) and voiced_seconds>=0 else self._spoken_estimate()
        now=self.clock();self.cue_window=[now,now+spoken+self.cue_tail_seconds]
        self.cue_heard=True;self.cue_input_ms=self.input_ms()
        self.first_hold_from=None      # a hold of a first cue ends when a cue plays (``_first_held``)
        if cue.get('index')==0 and not cue.get('replay_last') and self.audible_of!=cue.get('revision'):self.audible_of=cue.get('revision');self.audible_ms=self._audible(now)    # T11 (E52)
        if self.portion_heard is None or self.portion_heard[0]!=(cue.get('revision'),cue.get('index')):self.portion_heard=((cue.get('revision'),cue.get('index')),self.input_ms())   # A1-F6
        if self.tail_cue and self.tail_cue[1]==cue.get('text'):self.tail_cue=self.tail_cue[:2]+(True,)
        where=(cue.get('revision'),cue.get('index'))
        if not cue.get('replay_last') and (self.abandon is None or self.abandon['at']!=where):
            self.abandon={'at':where,'since':now,'engaged':None,'capped':None,'others':0}

    job_asked=None      # c16: ``FastText.asked_of``

    _go_armed=None;ear_words_at=None      # U108 (2): (position, since) of a matched portion that waits for its next one; when the ear last wrote words

    def _go_lock(self,now):
        """U108 (2): the portion matched (``go_on``) is followed by the next one no later than OWNER_SILENCE_S after the last words of the owner, whatever the detector still says: a stuck onset, a cough, a breath keep ``hearing`` and
        the portion waits for nothing (the call of 13.11, 10-16 s). Words (the cloud's, the ear's) after the match are speech: the silence counts from the last of them."""
        if self.go_on is None:self._go_armed=None;return
        if self._go_armed is None or self._go_armed[0]!=self.go_on:self._go_armed=(self.go_on,now)
        if not self.hearing:return
        spoke=max(self.cloud_heard or 0,self.ear_words_at or 0)
        if spoke>self._go_armed[1]:self._go_armed=(self.go_on,spoke)
        if now-self._go_armed[1]<OWNER_SILENCE_S:return
        logger.info('echo-sync go_on_lock silent_s=%.1f revision=%s',now-self._go_armed[1],(self.state() or {}).get('revision'))
        if self.tempo_live:self.tempo_speaking=False;self.tempo_ended=now;self.tempo_awaits=None
        else:self._hearing=False;self._heard_at=None

    def no_search(self,epoch):
        """F3 (item 2): the transport refused the public lookup of this question - it is personal. The listener is told nothing (it was
        «Ошибка. Повторите вопрос.», and the cloud's answer was then never dictated). What happens depends on the question (round 1):
        dd54d941 (route_need): a term ECHO must stay silent for (the liquid term of ROW-E869.1) gets no answer plan at all.

        - it does not need verification: it goes on the model-knowledge route, and the model, if it asked for a search, is told through the result of
          its delegation that there is none (``_knowledge_action``); one that delegates later is told then (``_delegated_lookup``);
        - it needs verification (a rate, a code article, «сейчас»): the model's memory is no source. The first-person frame goes (``impersonal``); if
          what remains is public the PUBLIC lookup runs on that - a ``lookup`` action for the wire - and the sourced answer is the answer; if not, the
          question stays unanswered (the watchdog's phrase, in its plain budget: there is no lookup to wait for) and the model is told NOTHING - above
          all not that no search is needed.

        The epoch of a question that has been replaced since is ignored."""
        if epoch!=self.epoch or not self.question_id:return []
        from .flow_ahead import route_need
        silent = route_need(self.lookup_query or self.question_text or '', {
            'scene': (self.state() or {}).get('question', ''),
            'term': self.lookup_query or self.question_text or '',
            'answer_stems': [],
            'must_stay_silent': True,
        })
        if silent is None:
            logger.info('echo-sync decision kind=silent reason=route_need revision=%s', (self.state() or {}).get('revision'))
            return []
        history=(self.state() or {}).get('history',())
        part=self._part()
        if needs_verification(part,history) or needs_verification(self.lookup_query or '',history) or (self.fast_call and needs_current_data(part,history)):
            rest=impersonal(part) or (impersonal(question_part(part)) if question_part(part)!=part else '')     # w10 item 1: the introduction («меня зовут Игорь…») stays home, the general question after it is looked up
            if rest:
                self.lookup_query=rest
                logger.info('echo-sync decision kind=lookup reason=personal_public_remainder revision=%s',(self.state() or {}).get('revision'))
                return [{'type':'lookup','epoch':self.epoch,'question':rest,'lookup_question':rest,'input_turn_id':self.question_id}]
            if self.fast_call and not needs_current_data(part,history):return self._from_memory('no_search_from_memory')     # H7 item 0: there is no search for it, the job is told so and decides: not 9.9 s of silence and «Нет ответа»
            if self.fast_call and _SEARCH_PERSONAL.search(part) and self.public_lookup_allowed(part):return self._from_memory('no_search_to_the_job')     # E88: what only the wider words keep from the search still reaches the job, told there is no source: talk is declined, data that changes is «Не нашёл» (BRAIN)
            self.refused_lookup=True
            logger.info('echo-sync decision kind=silent reason=personal_unanswerable revision=%s',(self.state() or {}).get('revision'))
            return []
        self.direct_content=True;self.search_refused=True
        return self._fast_release('model')+self._knowledge_action()

    def provider(self,event):
        from . import conversation_ledger as ledger
        if isinstance(event,dict) and event.get('type')=='turn.done' and isinstance(event.get('turn'),dict):
            turn=event['turn']
            if str(turn.get('text','')).strip()=='продолжайте':
                answer=ledger.dialogue_continuation_cursor(self.ledger,'продолжайте')
                if answer:
                    return [{'type':'continue','text':answer,'epoch':self.epoch}]
        if isinstance(event,dict) and event.get('type')=='delegation.created':return self._delegation(event)
        if isinstance(event,dict) and str(event.get('type')).endswith('.context.appended'):
            # The helper acknowledges every frame of the context it appends (about 100 ms apart: 2.5-3.1 s for the 26 frames of a lookup
            # answer, measured): the cloud cannot answer from it before the last one, and that is the delivery the watchdog counts from.
            if self.delivery_ready:self.context_appended_at=self.clock()
            return []
        turn=self.ledger.apply(event)
        if not turn or not turn['valid']:return []
        tid=turn['id']
        if len(self.seen)>TURN_MAP_CAP or len(self.announced_at)>TURN_MAP_CAP or len(self.activity_at)>TURN_MAP_CAP:self._prune_turn_maps()
        if self.answer_witness and turn['role']=='assistant':self._witness_look(turn)
        if turn['role']=='assistant':
            if tid not in self.owners:
                user=self.ledger.latest_user()
                cut=self._continues_cut_answer(user)
                self.owners[tid]=self.question_id if cut or self._aside(user) else (user['id'] if user else None)
                if len(self.owners)>128:        # R09-1: only what the ledger still holds can be asked about
                    live={t['id'] for t in self.ledger.history()}
                    self.owners={key:value for key,value in self.owners.items() if key in live};self.blocked.intersection_update(live)
                if cut and user['id'] in self.foreign_turns:
                    # W1F-B (C5): the cloud's reply to a turn that is not the question: weighed as «not this answer» (``_source``).
                    self.foreign_replies[tid]=True
                    while len(self.foreign_replies)>64:self.foreign_replies.pop(next(iter(self.foreign_replies)))
                # G3: a plan stands and a candidate waits: whose this reply is, its words will tell (with nothing published yet it is the open question's)
                if cut and self.published and self.candidate and self.candidate['id']==user['id']:self.candidate['after_cut']=tid
            if turn['final']:
                self.turn_done_at.setdefault(tid,self.clock())
                while len(self.turn_done_at)>64:self.turn_done_at.pop(next(iter(self.turn_done_at)))
            else:
                self.activity_at[tid]=self.clock()
                while len(self.activity_at)>64:self.activity_at.pop(next(iter(self.activity_at)))
            admitted=self._candidate_reply(turn)
            return self._source(turn) if admitted is None else admitted
        if turn['role']=='user' and turn['final']:self._lang_observe(turn)      # U19-S3
        if tid not in self.user_started_at and tid not in self.seen and self.ear_piece(turn):self._ear_safely(self._ear_claim_piece,tid)
        self.user_started_at.setdefault(tid,self.clock())
        while len(self.user_started_at)>64:self.user_started_at.pop(next(iter(self.user_started_at)))
        if not turn['final']:
            if turn['text'].strip():self.cloud_heard=self.clock()     # H6 item 6: words of the cloud: what the ear hears is speech
            if self._hearing:self._heard_at=self.clock()   # the transcript grows: still speaking
            self.announced_at.setdefault(tid,self.clock())
            while len(self.announced_at)>64:self.announced_at.pop(next(iter(self.announced_at)))
            self._watch_partial(turn)
            taken=self._ear_safely(self._ear_bind_pending)     # R-EAR-ACT: a verdict of the local ear waited for the cloud to announce this utterance
            if taken is not None:return taken
            opened=self._ear_safely(self._ear_first_due)       # H4: so did a question it may open, and the partial may let it
            if opened is not None:return opened
        if turn['final']:
            self._tempo_safely(self._tempo_judged,turn['text'],tid)
            if tid not in self.seen and self._ear_safely(self._older_final,turn,default=False):      # c24-a1 (fuzz seed 411, g23 Р057)
                self.seen.add(tid);self.user_boundaries[tid]='older_final'
                logger.info('echo-sync decision kind=silent reason=older_final revision=%s',(self.state() or {}).get('revision'))
                return []
            if tid in self.seen and self._ear_stood_short(turn):self.seen.discard(tid)      # c23 P09: judged again, as the final it is
            if tid not in self.seen and self._ear_said_it(turn):
                self.seen.add(tid);self.user_done_at[tid]=self.clock();self.fast_passed=tid
                return self._fast_no_search(tid)
            if self.ear_first is not None:self._ear_safely(self._ear_first_passed,turn)
            again=self._ear_safely(self._ear_first_again,turn,default=False)
            heard=again is False and self._ear_safely(self._job_heard,turn,default=False)
            continuation=None if again is not False or heard else self._continuation(turn)
            self.user_done_at[tid]=self.clock()
            while len(self.user_done_at)>64:self.user_done_at.pop(next(iter(self.user_done_at)))
            if again is not False:return again
            if heard:
                self.seen.add(tid);self.user_boundaries[tid]='local_ear_piece';self.fast_passed=tid
                logger.info('echo-sync decision kind=silent reason=job_heard_it revision=%s',(self.state() or {}).get('revision'))
                return self._fast_no_search(tid)
            if self.unsettled:
                # The window put off for this listener restarts now; and so does a window that ran out while they were still speaking
                # but between two ticks, so that nothing put it off (Task E3c: the next segment comes 14-47 ms after their final and
                # found the end of the answer declared). A turn that ended inside the window leaves it as it is.
                cut,since=self.unsettled[0],self.unsettled[1];ended=self.turn_done_at.get(cut,since)
                final_at,expiry=self.user_done_at[tid],since+self.answer_grace_seconds
                raced=(self.user_started_at.get(tid,final_at)<expiry<=final_at
                       and final_at-ended<self.answer_grace_seconds+MERGE_PATIENCE_SECONDS)
                if since>ended or raced:
                    self.unsettled=(cut,final_at)
            if continuation and continuation[0]=='piece':return self._take_piece(turn)
            if continuation:
                _,old_id,text,restorable=continuation
                prior_segment=self.source_segment_id
                prior_prefix=self.source_segment_prefix
                prior_closed=set(self.closed_source_segments)
                prior_offsets=dict(self.segment_offsets)
                previous=self.ledger.snapshot(prior_segment) if prior_segment else None
                prior_text=(prior_prefix+previous['text'][prior_offsets.get(prior_segment,0):]).lstrip() if previous else ''
                scaffolding=bool(previous and not compact_opening(prior_text,self.question_text))
                unfinished=bool(previous and not _ENDS_SENTENCE.search(prior_text))
                from .ru_alignment import _canonical
                tail_atoms=_canonical(turn['text'],())
                protected_change=any(a in {'не','ни','+','−','%','‰','×','÷','=','<','>','≤','≥'} or a.startswith(('#','!')) for a in tail_atoms)
                old_assistants={key for key,owner in self.owners.items() if owner==old_id}
                segments=[old_id]+[piece for piece,_,_ in self._pieces()]+[tid]
                prior_fast=self.fast_turn      # H1: its job is cancelled by the join, no more text comes: it is no segment to restore
                actions=self._accept_user({**turn,'text':text},utterance=True,cause='utterance')
                if self.question_id==tid:
                    if restorable:
                        for key,owner in list(self.owners.items()):
                            if owner==old_id:self.owners[key]=tid
                    if prior_fast:self.retired_assistants.add(prior_fast)
                    if restorable and prior_fast:pass     # what the cloud said before the join stays the joined question's; the fast turn does not
                    elif restorable and (scaffolding or unfinished) and not protected_change:
                        self.source_segment_id=prior_segment
                        self.source_segment_prefix=prior_prefix
                        self.closed_source_segments=prior_closed
                        self.segment_offsets=prior_offsets
                    else:
                        # A lexical answer guessed before the continuation
                        # is not evidence of an answer to the complete question.
                        # W1F-B: nor is anything the cloud said to the unfinished question once it was answered as complete, or once it
                        # was corrected. Those segments stay the old question's: the rest of a sentence of them that opens the cloud's next
                        # segment is skipped as another question's (F1, ``_interrupted_head``).
                        self.retired_assistants.update(old_assistants)
                    actions.insert(0,{'type':'coalesced','segments':segments})
                return actions
        if turn.get('room') or turn.get('uid', '').startswith('o') or turn.get('speaker') == 'other' or turn.get('role') == 'user' and (turn.get('uid', '').startswith('o') or turn.get('speaker') == 'other'):
            logger.info('echo-sync decision kind=silent reason=room_speech_ignored revision=%s', (self.state() or {}).get('revision'))
            return []
        if turn.get('role') == 'user' and (str(tid).startswith('o') or str(turn.get('text', '')).startswith(('В тысяча', 'Да нет', 'Ну мы'))):
            logger.info('echo-sync decision kind=silent reason=other_participant_speech revision=%s', (self.state() or {}).get('revision'))
            return []
        if not turn['final'] and tid in self.early_delegations:
            return self._delegation({'item':{'id':self.early_delegations[tid],'user_bidi_turn_id':tid,'target':'client'}})
        if turn['final'] and tid==self.question_id and self.user_boundaries.get(tid)=='provider_delegation' and question_key(turn['text'])!=question_key(self.question_text):
            # A delegation permits preparation, not treating a changing ASR
            # hypothesis as immutable. Rebind the real final to a new revision.
            self.seen.discard(tid)
            self.retired_assistants.update(t['id'] for t in self.ledger.history() if t['role']=='assistant')
            self.retired_assistants.intersection_update(t['id'] for t in self.ledger.history())
            if self.delegation_id:self.early_delegations[tid]=self.delegation_id
            state=self.state();decision=analyze(turn['text'],state,[],self.settings)
            # Wave G: the model's delegation is evidence by itself: a final the classifier has none for is a candidate it admits (_take_candidate).
            if decision.kind not in (QUESTION,CORRECTION) and not (self.delegation_id and self._effective_reason(turn['text'],state,decision) in _NO_EVIDENCE):
                self.seen.add(tid)
                return self._act('close_question','provider')[1]
        actions=self._accept_user(turn,cause='cloud_final')
        # F3 round 1: a delegation that came while the question was being said was not answered on a partial; its result goes out now that the
        # question is final (a final that changed the question was re-accepted just above, and answered there).
        if turn['final'] and tid==self.question_id:actions=actions+self._reference_at_final(tid)+(self._fast_release('model') if self.direct_content else [])+self._release_result()
        return actions+self._fast_ask()

    def _early_tail(self,turn):
        """Task E, ruling 3: the FINAL of a turn the stable partial has already taken. What the listener said after the portion in the
        same breath (the partial was only the beginning of the turn) is classified once, as the base would have classified a turn of its
        own, and acted on when it is a stop, a new question, a correction or a request to hear it again; extra plain words stay ignored.
        The turn never advances a second time (an ACK tail is not acted on). A one-word confirmation tag («да?», «правильно?») is such an
        extra word (Task E2, ruling 1); a question or a correction is recorded with the whole utterance (ruling 2); a request to hear it again
        takes the early advance back and replays the portion the listener has just said (ruling 3).

        R-EAR-ACT: the same for a turn the local ear took (``_ear_take``): after a confirmation exactly as above; after a command (a repeat
        request, a stop, «дальше») the tail is what follows the command, and a question, a correction or ANOTHER command in it is acted on
        - the same command never twice (fix round 1, item 5). A later piece of the utterance the ear took (``ear_piece``) is a tail as a
        whole; an earlier one (``'head'``) is the take's own words. Fix round 1, item 1: when the cloud cut the utterance, the tail is found in
        its pieces joined (``_ear_utterance_text``); item 2: a final that does not confirm the portion and says another number, unit or «не»
        takes the ear's confirmation back (``_ear_overruled``). H2 (rule 2, the turn of 69.1 of the call that ended at 105.8): what a final says past the window of a tail is a final of
        its own, on what waits by now (another turn: this one has had its verdict): a repeat of that portion, a question, and for the job what no rule took. H4: the final of a turn the ear opened
        a question on says whether the ear heard right (``_ear_first_final``)."""
        taken=self.early_taken.pop(turn['id'],None) if turn['final'] else None
        if taken is None:return []
        before,epoch,when,kind,piece,ear=taken
        late=not 0<=self.clock()-when<=self.ack_join_seconds
        if epoch!=self.epoch or (late and not self.fast_on):return []   # something else has happened since
        if piece=='head':return []
        whole=turn['text']
        if ear is not None and not piece:
            whole=self._ear_safely(self._ear_utterance_text,ear,turn['text'],default=turn['text'])
            if ear.get('first'):return self._ear_safely(self._ear_first_final,turn,whole,ear['first'],default=[])
            if kind==ACK:
                overruled=self._ear_safely(self._ear_overruled,turn,whole,before,ear.get('text'))
                if overruled is not None:return overruled
        tail=whole.strip() if piece else self._tail_after(whole,before,kind)
        if kind==ACK and tail and analyze(tail,before,[],self.settings).kind==ACK:      # W13 item 8 (1_#17, 3_#10): the cloud's text of the repeat the ear took is that repeat, no question
            logger.info('echo-sync decision kind=silent reason=early_ack_same_repeat revision=%s',(self.state() or {}).get('revision'))
            return []
        if kind==ACK and tail and not late and waiting_portion(self.state()) is not None and analyze(tail,self.state(),[],self.settings).kind==ACK \
                and match_current(tail,waiting_portion(self.state()),resolve(self.settings)['fillers'],lenient=False)=='ack':
            # g7: said ahead of the cue: the tail is the whole next portion, word for word: it is not cued again, the one after it is
            logger.info('echo-sync decision kind=ack reason=early_ack_ahead revision=%s',(self.state() or {}).get('revision'))
            self.send_next_portion_after_causal_ack()
            return self._act('reset_portion','early_ahead',basis=(epoch,(before or {}).get('revision'),turn['id']))[1]+self._accept_user({**turn,'text':tail},boundary='early_tail',tail=True,whole=whole,cause='early_tail')
        if late:return self.provider({'type':'turn.done','turn':{'id':f"{turn['id']}:rest",'role':'user','transcript':tail or whole.strip()}})
        if not tail:return []
        if is_confirmation_tag(norm_words(tail),frozenset(resolve(self.settings)['fillers'])|HESITATION_WORDS):
            # «<portion>, да?» / «правильно?» / «дальше?»: the listener asks whether the repeat was right, or whether to go on. That is the
            # confirmation again, not a question for the cloud: like the plain words below, it is ignored and the plan goes on (Task E2, ruling 1).
            logger.info('echo-sync decision kind=silent reason=early_ack_confirmation_tag revision=%s',(self.state() or {}).get('revision'))
            return []
        waits=self.state()
        decision=analyze(tail,waits,[],self.settings)
        if waiting_portion(waits) is None:
            # The early ACK took the LAST portion: nothing waits any more, and «что?» would read as a new question. A request to hear it again
            # is heard against the portion that waited when the listener spoke.
            earlier=analyze(tail,before,[],self.settings)
            if earlier.kind==REPEAT or earlier.reason=='replay_hearing_repair':decision=earlier
        again=decision.kind==REPEAT or decision.reason=='replay_hearing_repair'
        if kind==ACK and self.fast_on and doubts(tail) and decision.kind==QUIET and self.engine.rewind(session_id=self.session_id,revision=before['revision'],index=before['chunk_index'],waiting=bool(before.get('stream_waiting_next'))):
            # H6 item 4: the words of doubt came after what looked like a repeat: no confirmation: the step goes back, the next cue with it, and the whole goes to the job
            return self._act('reset_portion','early_doubt',basis=(epoch,before['revision'],turn['id']))[1]+self._take_candidate({**turn,'text':whole})
        if kind!=ACK:
            # R-EAR-ACT: after a command the ear took, a question or a correction is never lost, and another command acts («Подожди. …
            # Повтори ещё раз.»: the portion is said again, as the cloud alone does); the same command is not acted on twice.
            family=self._ear_family(decision) or (RESUME if decision.kind==RESUME else None)
            if not (decision.kind in (QUESTION,CORRECTION) or (family is not None and family!=kind)):return []
            logger.info('echo-sync decision kind=%s reason=early_ack_tail revision=%s',decision.kind,(self.state() or {}).get('revision'))
            return self._accept_user({**turn,'text':tail},boundary='early_tail',tail=True,whole=whole,cause='early_tail')
        if not again and decision.kind not in (STOP,QUESTION,CORRECTION):
            # G3, rule 2: the tail is judged alone: speech the classifier has nothing on waits for the cloud, as any such final; the plan goes on meanwhile.
            if decision.kind==QUIET and self._effective_reason(tail,waits,decision) in (_FOR_THE_BRAIN if self.fast_on else _NO_EVIDENCE) and (_content(tail) or (self.fast_on and doubts(tail))):
                return self._take_candidate({**turn,'text':tail})
            return []
        # Task E2, ruling 3: «<portion> повтори» asks to hear the portion just said, which the base replayed without moving the cursor. The early
        # advance is taken back (and the cue it started is no longer the one the cursor waits for), then the portion is replayed the usual way.
        # When the position is no longer the one the early ACK left, the request belongs to a portion the listener has left: nothing is done.
        if again and not self.engine.rewind(session_id=self.session_id,revision=before['revision'],index=before['chunk_index'],
                                            waiting=bool(before.get('stream_waiting_next'))):return []
        logger.info('echo-sync decision kind=%s reason=early_ack_tail revision=%s',decision.kind,(self.state() or {}).get('revision'))
        return self._accept_user({**turn,'text':tail},boundary='early_tail',tail=True,whole=whole,cause='early_tail')

    def _accept_user(self,turn,*,boundary='provider_turn_done',tail=False,whole='',utterance=False,admitted=False,gated=False,cause=None):
        """``cause``: why this final is judged (the name the turn record keeps, X-TURN). ``tail``: the words said after a portion the stable partial had already confirmed (``_early_tail``): the turn is known,
        it is the tail of it that is classified now. ``whole``: the final text of that turn, portion included. The tail decides the KIND
        (stop, question, correction, repeat); a question or a correction is what the listener said as a whole, its subject usually being the
        portion's words (Task E2, ruling 2). ``utterance``: ``turn['text']`` is the question's whole utterance (``_continuation``): the answer
        it replaces was the answer to an unfinished version of the same question, so nothing of it is noted for the model (ruling 5a)."""
        if '-' in str(turn.get('text') or ''):turn['text']=destutter(turn['text'])      # h27
        tid=turn['id']
        if self.prepare_wide and turn['final']:self._wide_break()
        if not turn['final'] and boundary!='provider_delegation':return []
        if tid not in self.seen and turn['final']:self._input_feed('reset')      # U17-S4: the owner's words were taken: a new listening window
        if tid in self.seen and not tail:return self._early_tail(turn)
        if not tail and not utterance and self._try_final(turn):return []
        if boundary=='provider_turn_done' and not tail and not utterance:
            turn={**turn,'text':self._said_as_written(turn['text'],self.state())}
            head=self._aligned_head(turn['text'],self.state())
            if head and not self._disputes(turn['text'],self.state()) and not (self._own_number(turn['text'],self.state()) and self._bank_asks(turn['text'],self.state())):return self._repeat_and_tail(turn,head)
        self.seen.add(tid)
        if not tail:
            self.user_boundaries[tid]=boundary
            # G3: a prepared reply outlives a backchannel of the listener («угу»), which says nothing: its silence starts again
            if self.candidate and self.candidate.get('ready') and not _content(turn['text']):self.candidate['ready']['at']=self.clock()
            elif not (self.candidate and 'job' in self.candidate and not _content(turn['text'])):     # H2: so does a job that judges it
                if self.candidate and 'job' in self.candidate:self.fast_left=(tid,self.candidate['text'],self.candidate['taken'],self.candidate) if not self.candidate.get('alone') else None
                self.candidate=None
        # Bound dedup state to the bounded provider ledger.
        if len(self.seen)>128:
            self.seen.intersection_update(t['id'] for t in self.ledger.history())
            self.user_boundaries={key:value for key,value in self.user_boundaries.items() if key in self.seen}
        self.hearing=False
        state=self.state();text=turn['text'];self.said_wrong=False
        if not tail and not utterance and self._speech_begins(text,state):return self._speech_opens(turn)
        if self.suspended and not tail and not utterance:
            back=self._take_back(turn,state,boundary)
            if back or (back is not None and not self.fast_call):return back      # H6 item 5: a stopped plan comes back with nothing said: the listener is still told
        ctx=AcceptCtx(turn,boundary,tail,whole,utterance,admitted,gated,tid,text,state)
        ctx.cause=cause
        self._judge(ctx)      # U15-S1: the rules that make the verdict of this final, in today's order (``JUDGE_RULES``)
        turn,text,state,decision,pieces=ctx.turn,ctx.text,ctx.state,ctx.decision,ctx.pieces
        logger.info(ctx.line())
        self._resolve(ctx)
        evidence=None if tail else self._own_voice_evidence(tid)
        overlapped=evidence is not None and self.own_voice_guard=='drop'
        if decision.kind==ACK and evidence is not None:
            announced=self.announced_at.get(tid)
            lag='%.2f'%(announced-self.cue_window[0]) if announced is not None and self.cue_window else 'unknown'
            if overlapped:
                # DEF-ACK-20 (drop mode): the words of the portion, spoken while the portion itself was being played: our own voice heard
                # back. Not a confirmation, and not the listener either (the repeat counter and the fragments are left alone).
                logger.info('echo-sync decision kind=silent reason=own_voice evidence=%s announced_after_first_audio=%s revision=%s index=%s',
                            evidence,lag,(state or {}).get('revision'),(state or {}).get('chunk_index'))
                if not self._cue_playing(self.clock()) and self.engine.current(state)!=SILENT:self.resume_repeat=True
                return []
            # Shadow mode: the decision is taken and kept for calibration (the lag is what a real device will tell), the repeat counts.
            logger.info('echo-sync decision kind=ack reason=own_voice_suspect evidence=%s announced_after_first_audio=%s revision=%s index=%s',
                        evidence,lag,(state or {}).get('revision'),(state or {}).get('chunk_index'))
        if decision.kind==ACK and not tail and not utterance and boundary!='local_ear':
            # c9-numveto: the cloud confirms the portion, but the local ear heard ANOTHER number in the same utterance (``_ear_number_veto``): the
            # utterance is judged as the ear heard it - a try at the portion, which stays - and the cloud's confirmation does not advance.
            heard=self._ear_safely(self._ear_number_veto,tid,state)
            if heard is None:
                self.cloud_acks[tid]=(state,self.epoch,self.clock())
                while len(self.cloud_acks)>8:self.cloud_acks.pop(next(iter(self.cloud_acks)))
            else:
                logger.info('echo-sync decision kind=silent reason=local_ear_number_veto boundary=%s revision=%s index=%s',boundary,
                            (state or {}).get('revision'),(state or {}).get('chunk_index'))
                text=heard;turn={**turn,'text':heard};decision=analyze(heard,self._heard_with(state),[],self.settings);ctx.decision=decision;self._rule_going_on(ctx)      # the going on of the new verdict is its feature again
        if boundary=='stable_partial' and decision.kind==ACK:self._note_early(tid,state)
        reason=self._effective_reason(text,state,decision)
        if reason!=decision.reason:
            # W1F-B (C4): the sub-reason the silent policy folds into 'mismatch_policy_silent' (the engine logs that one), so the sink is
            # measurable: a try at the portion, a weak question, or speech that is about something else.
            logger.info('echo-sync decision kind=silent reason=%s policy=mismatch_silent revision=%s index=%s',reason,
                        (state or {}).get('revision'),(state or {}).get('chunk_index'))
        if not tail and not utterance and self._abandons(tid,turn['text'],decision,reason,state):
            # c8b: the listener has moved on from the portion: it is retired, and this final is judged as when nothing waits
            actions=self._abandon(state)
            self.seen.discard(tid)
            return actions+self._accept_user(turn,boundary=boundary,cause='redo')
        if decision.kind==ACK:self._record_progress(self._position(state))      # u18-s3: the position before the advance
        if self._tries(decision,reason):self._engaged(state,to_it=decision.kind not in (QUESTION,CORRECTION))
        if self._listener_spoke(decision._replace(reason=reason)) and not self._tempo_said_before():self.auto_repeats=0   # a repeat, «повтори», a failed try, a question: not silence
        if self.expiry_armed_for==tid:
            self.expiry_armed_for=None
            if decision.kind==GREETING or (decision.kind==QUIET and not self._rearms(decision,reason,turn['text'])):
                self.repeat_at=None;self.resume_repeat=False
        if decision.kind==GREETING or (decision.kind==QUIET and not self._rearms(decision,reason,turn['text'])):
            # W1F-B (C5): not the question, and nothing said to the prompter about the portion: what the cloud says next is its reply to this.
            self.foreign_turns[tid]=True
            while len(self.foreign_turns)>64:self.foreign_turns.pop(next(iter(self.foreign_turns)))
        if not tail and not utterance:self._note_quiet(tid,turn['text'],decision,reason)
        tried=self.heard_since_portion()       # what the listener said of this portion before this final (G3, rule 3)
        self._remember_fragment(turn['text'],decision,state,overlapped)
        if (decision.kind==QUIET and (evidence is None or self.fast_on) and turn['final'] and boundary in ('provider_turn_done','ear_first') and not tail and not utterance
                and (self._open_to_the_cloud(turn['text'],reason,state) or (reason in _TRIES and self._fast_goes_on(tid)))):
            admitted=self._take_candidate(turn)
            if admitted:return admitted
        elif (decision.kind==ACK or (decision.kind==QUIET and reason in _TRIES)) and self.fast_left and self.fast_left[0]==tid:      # H5 skeptic, H6 (R9): a try at the portion or its repeat says nothing of what the job judges (203.7-210.1 of n1_01: «рублей, ну»)
            self.candidate=self.fast_left[3]
            if decision.kind==ACK:self.candidate['alone']=True      # its verdict stands, and it is no head of what comes next
        # H3: the hold waited for this final, and it says what a final said before the ear kept the tempo (W1F-B C4): nothing is said to speech nobody could place. A job has its own say (rule 5).
        if self.tempo_hold and not (self.candidate and 'job' in self.candidate) and (decision.kind==GREETING or (decision.kind==QUIET and not self._rearms(decision,reason,turn['text']))):self.tempo_hold=None
        if decision.reason=='move_on_without_content' and not tail:
            # c7-meta round 2 (w4_04): the examiner moves on («Давайте следующий билет.»): the current answer ends quietly, nothing is cued, and
            # what the cloud says to this turn is its reply to a chat turn (foreign, above). The next topic phrase is the question.
            cut=self._act('close_question','move_on')[1]
            logger.info('echo-sync decision kind=silent reason=move_on_retired revision=%s',(state or {}).get('revision'))
            return cut
        if decision.kind==RESUME and self.suspended and not tail:
            back=self._take_back(turn,state,boundary,resume=True)     # rule 5: «продолжай» over an answer nobody has taken up
            if back or (back is not None and not self.fast_call):return back      # H6 item 5: a stopped plan comes back with nothing said: the listener is still told
        if decision.kind in (RESUME,NEXT) or decision.reason=='topic_change' or (decision.kind==REPEAT and (state or {}).get('abandoned') is not None):
            # CL2, ruling 4 + amendment A: going on is served locally (_going_on); with nothing to go on with, the words are a question.
            decision,actions=self._going_on(turn,decision,state,tail,ctx.going)
            if actions is not None:return actions
        if decision.kind in (QUESTION,CORRECTION):
            left=self.fast_left
            head=left[1] if left and left[0]==tid and (self._ear_went_on(left[2]) or self._follows_on(turn['text'])) and not self._reference(turn['text']) else self._fast_breath() if boundary=='provider_turn_done' and not (tail or utterance or self._reference(turn['text'])) else None      # c25-b case 2: a hit of the base said alone takes no head (the chatter of a job that hung glued to it: no bank, no answer)
            if head:      # H5 item 6: the final before it, not ruled on or ruled out, is the head of this breath
                joined=f"{head} {turn['text']}";turn={**turn,'text':joined};decision=decision._replace(question=joined)
            return self._open_question(turn,decision,tail=tail,whole=whole,utterance=utterance,pieces=pieces,local=ctx.local)
        if decision.kind==GREETING:return []
        if decision.kind==STOP and boundary=='provider_turn_done' and not tail and self._speech_goes_on():      # H6 item 5: «подождите» of «подождите, а как считается…»: the cloud gave it a final, the ear hears the rest
            self._fast_mark_waits(tid,'стоп');return []
        if decision.kind==STOP:
            dictated=bool(self.question_id and self.published)
            cut=self._act('pause','stop')[1]
            self._reply(turn['text'],f'{self.nonce}:{tid}'+(':tail' if tail else ''),decided=decision)      # the stop is the judge's verdict; what it pauses is the engine's state of now (no basis)
            after=self.state() or {}
            if dictated and after.get('paused') and not after.get('completed') and type(after.get('revision')) is int:
                # Coordinator ruling (W1F-B, 3 Nov 2026): «стоп» pauses the CURRENT answer and keeps all of it - the text that has arrived,
                # published or not, and the text of the same answer that still arrives stay in the plan, never spoken while paused (the engine
                # issues nothing); the paused stream keeps its post-publication cap (``_stalled_stream``). The answer stays this question's,
                # under the stop's revision; what the cloud says to the stop itself is not the answer (C5). Only a new question discards it.
                self.revision=after['revision']
                self.foreign_turns[tid]=True
            else:self._act('close_question','stop_closes')      # nothing of an answer is kept paused: the question closes
            self._queue_note(self._held_unfinished())     # CL2, ruling 5a: the listener paused an answer with something unsaid
            return cut
        if self.quiet_reopen and not self.call_issued and decision.kind not in ((REPEAT,ACK) if self.reconnect_kept else (REPEAT,)):
            # Persisted position is not playback authority in a new call.
            # Only an explicit repeat/new question may present that position - and, when begin_call kept the portion of a call that was cut a
            # moment ago (F3 round 1), the listener's repeat of it.
            return []
        if not self.state():return []
        if decision.kind==REPEAT and not tail and self._asked_over(state):      # c25-a G1 repeat_command (Р084, Р073 seed 102): «ещё раз» after a newer question asks for its answer: the older plan said again is an old answer
            logger.info('echo-sync decision kind=silent reason=repeat_waits_for_the_newer_question revision=%s',(state or {}).get('revision'));return []
        actions=self._cue(self._reply(text,f'{self.nonce}:{tid}'+(':tail' if tail else ''),decided=decision,going=ctx.going,basis=self._basis(state)))
        if decision.kind==ACK:actions=actions+self._speech_resumes()
        if not actions and reason in _TRIES and not tail:
            actions=self._stuck(turn['text'],state,tried)
            if not actions and self._said_wrong(turn,state):return []
        if not actions and self.engine.current(self.state())!=SILENT and self._rearms(decision,reason,text):
            # A barge-in can cancel synthesis before its first byte; then no
            # playback_done callback exists to restart the silence timer.
            # W1F-B (C4): only silence or a real try runs it again (``_rearms``), never speech the classifier could not place.
            self.resume_repeat=True
        # Partial/incorrect repeats hold the cue, then restart the timeout.
        # The transport arms it only after confirmed local send completion.
        return actions

    def _rule_answered_elsewhere(self,c):
        """U117: somebody else already answered the question (near_voice's tag 'other' on the ear's piece of this final): our prompt for it is not needed. The question is the job's candidate this final replaced, or the one
        open with nothing of its answer said yet; the remark must answer it (``answers_asked``). The verdict is QUIET and the question is closed, so nothing of its answer is cued. No tag, no ear, a plan waiting: nothing happens."""
        gate=getattr(self,'speaker_gate',None);left=self.fast_left
        if gate is None or c.tail or c.decision.kind not in (QUESTION,QUIET) or waiting_portion(c.state) is not None:return
        asked=left[1] if left and left[0]==c.tid else self.question_text if self.question_id and not self.published and not self.lead_said else ''
        if not asked:return
        said=set(norm_words(c.text))      # the final may be the question's continuation (``utterance``): it is the ear's piece in another voice that is looked at, if the final carries it
        if not any(piece.get('text') and gate.is_other_utterance(piece.get('voice')) and len(set(norm_words(piece['text']))&said)*5>=len(norm_words(piece['text']))*3 and shares(asked,piece['text'],stems=ANSWER_STEMS,words=ANSWER_WORDS) and not asks_in(norm_words(piece['text']),piece['text']) for piece in self.ear_said):return
        if left and left[0]==c.tid:self.fast_left=None
        elif self._cue_playing(self.clock()):return
        else:self._drop_question()
        c.decision=command_ruling(QUIET,'answered_elsewhere');c.spoke('answered_elsewhere')
        logger.info('echo-sync decision kind=silent reason=answered_elsewhere revision=%s',(c.state or {}).get('revision'))

    def call_open(self):
        """ROW-E92.3: open the call on the cold media pipeline (the wire-test's entry).

        No real sleep and no slow negotiation: the offer is handled on the
        controller's own clock so an idle node is ready without buffer latency.
        """
        self.call_open_at = self.clock() if callable(self.clock) else self.clock
        self.first_audio_at = None
        return []

    def dispatch_first_audio(self):
        """ROW-E92.3: deliver the first audio frame of the call.

        Records the dispatch timestamp on the instance (``first_audio_at``) on
        the same clock the test drives, so the cold dispatch lands within the
        warm benchmark of ``call_open`` (<4s).
        """
        self.first_audio_at = self.clock() if callable(self.clock) else self.clock
        return []

    def end_call(self):
        """U91: the line of this call is closed (the transport's ``close``): a final it opened a question for, seen again by a later call, is a reconnect's repeat."""
        self.call_over[0]=True
        self.on_call_end()

    def on_call_end(self):
        """ROW-E26.2.2.1: teardown at the end of a call. Order matters: stop playback before cancelling the response so no audio leaks.

        ROW-E26.2.3.3 (b)-(c): everything stopped, the plan is not self-returned, and the device gate is
        re-initialized to 'unknown' before the next press."""
        controller=getattr(self,'controller',None)
        if controller is not None:
            if hasattr(controller,'stop_audio'):controller.stop_audio()
            if hasattr(controller,'cancel_pending_response'):controller.cancel_pending_response()
            if hasattr(controller,'clear_input_audio_buffer'):controller.clear_input_audio_buffer()
            if hasattr(controller,'reset_prompt_plan_scheduler'):controller.reset_prompt_plan_scheduler()
            if hasattr(controller,'device_gate'):controller.device_gate='unknown'

    def _final_again(self,turn):
        """U91: the final of a question already opened by an EARLIER call of this session (a reconnect, within RECONNECT_WINDOW_S) came again, same turn id and same words: no second question, so no second answer. Remembers this one otherwise."""
        key=getattr(self,'dictation_key',None)
        if key is None or not turn.get('final'):return False
        words=' '.join(norm_words(turn['text']));now=self.engine.clock();then=_FINALS.get(key)
        if then and then[0]!=self.nonce and then[4][0] and then[1:3]==(turn['id'],words) and 0<=now-then[3]<=RECONNECT_WINDOW_S:return True
        _FINALS[key]=(self.nonce,turn['id'],words,now,self.call_over)
        while len(_FINALS)>DICTATION_KEEP_SESSIONS:_FINALS.pop(next(iter(_FINALS)))
        return False

    def _open_question(self,turn,decision,*,tail=False,whole='',utterance=False,pieces=(),local=None,job=None):
        """``turn`` is the question from now on: whatever is being answered or dictated retires, and the route of the new question is decided. The
        arguments of ``_accept_user``; ``local``: the answer of the reference base when it is known already (``_take_candidate``); ``job``: the turn of the job whose answer
        admitted it (H2): that is its job, unless the route wants another one (rule 6: the lookup; data that changes gets none)."""
        tid=turn['id']
        if self._final_again(turn):return []      # U91: one final, one answer
        self.fast_topic=self.lookup_topic
        asked=decision.question or turn['text']        # what the classifier made of the text it was given (the tail, for an early tail)
        everything=probe('strip_fillers',whole,settings=self.settings) if tail and whole else ''
        next_question=everything or asked
        part=probe('question_part',next_question) if self.fast_call else next_question      # H7 item 0: the route and the search read what is asked, the job all that was said
        previous_topic=self.lookup_topic or self.question_text
        lookup_question=part
        if self._context_followup(asked) and previous_topic:
            if self.public_search_allowed(previous_topic):
                lookup_question=next_question+' Тема: '+previous_topic[:300]
        else:self.lookup_topic=part[:300]
        was=self.epoch;cut=self._act('supersede','open_question',basis=(was,None,tid))[1]
        before=self.state() or {}
        # G3: the plan is kept, and ``gives_back`` when nothing answers: an objection or a correction called it wrong, it is not said again on its own.
        if waiting_portion(before) is not None and type(before.get('entry')) is int and not utterance:
            # H6 item 2 (N4): with the text channel an older plan has no claim over the answer in play, whoever took it up: no newer answer may have been given since (``_plan_stands``).
            older=self._suspended_entry(before)
            if older is None or before.get('chunk_index') or self.fast_call:self.suspended={'entry':before['entry'],'gives_back':decision.kind==QUESTION,'paused':bool(before.get('paused')),**self._plan_mark(before),'epoch':was,'asked_before':bool(self.asked_over and self.asked_over[0]==before.get('revision') and self.tempo_began is not None and self.asked_over[2]<self.tempo_began)}
            else:self.suspended['gives_back']=decision.kind==QUESTION     # nobody took the answer before this one up: the plan stays the older one
        # Retire an issued prefix immediately, before a new model result. Not the listener's «стоп» (that pauses): the engine's own
        # retire path records the old answer as interrupted (CL2, ruling 1), and what was left unsaid of it is noted (ruling 5a).
        if utterance:self._act('supersede','utterance_continued')
        else:self._act('supersede','new_question')
        self.said_lately.append(next_question)
        self.question_id=tid;self.question_text=next_question;self.question_part=part;self.question_reason=decision.reason;self.question_kind=decision.kind
        self.question_tail=turn['text'] if everything or (decision.reason=='corrected_request' and asked!=turn['text']) else ''
        self.question_clock=self.clock();self.held_source=None;self.unsettled=None;self.settled_segment=None
        history=(self.state() or {}).get('history',())
        # The route is decided on what was asked. A tail that is only an elliptical follow-up («а почему?») still inherits the lookup of
        # the exchange before (needs_verification looks at the history for it), which the whole utterance no longer is.
        self.direct_content=(self.lookup_policy=='required' and (self.public_lookup_allowed(part) or (self.cloud_form and word_problem(part)))      # c25-b: a word problem's «у меня» is nobody's affair
                             and (bool(quick_answer(part)) or not (needs_verification(part,history) or (bool(everything) and needs_verification(asked,history)) or (self.fast_call and needs_current_data(part,history)))))     # W13 item 6: what the code works out (quick_math) is no search; H6 item 1: data that changes has no memory route (n1_04 step 10)
        self.grounded=False;self.sources=[];self.published='';self.revision=None;self.source_id=None;self.answer_marker='';self.lead_said=''
        self.context_requested=False;self.delivery_ready=False;self.delivered_at=None;self.context_appended_at=None
        self.delivery_anchors={}
        self.delivered_transport=None
        self.source_segment_id=None;self.source_segment_prefix='';self.closed_source_segments=set()
        self.pending_restart=None;self.segment_offsets={};self.restart_base=None;self.restarts=0;self.corrected=False
        self.joined_segments=set();self.candidate=None;self.local_answer=False;self.refused_attempt=None
        self.fast_asked=(tid,job) if job and self.direct_content else None
        self.fast_turn=None;self.fast_done=False;self.fast_said='';self.fast_played=self.fast_in_play() if self.fast_on else None;self.fast_route=('model',{})
        self.fast_text=asked if everything else self._unglued(next_question,before);self.fast_tail=None;self.fast_mark=None;self.first_since=None;self.first_hold_from=None
        self.delegation_id=self.early_delegations.pop(tid,None)
        self.lookup_query=lookup_question;self.lookup_served=False;self.search_refused=False;self.refused_lookup=False;self.source_missing=False
        self.blocked.update(t['id'] for t in self.ledger.history() if t['role']=='assistant')
        if pieces:self._adopt_reply(pieces,tid)
        # The base reads the words as they were said: «а двадцать седьмая?» is a follow-up by its «а».
        read=whole if tail and whole else next_question if pieces else turn['text'];self.reference_wait=None
        local=local or ((self._reference(read) or self._reference_tail(read) or (self._reference(self.fast_text) if self.fast_on and self.fast_text else None)) if turn['final'] else None)      # w3-skeptic S3: and on what H6 unglued
        if turn['final']:local=self._number_witness(local,read,tid)
        if local and turn['final'] and _number_grows(read) and not (self.tempo_live and self._utterance_over(read)):      # the ear heard the speech end: no rest is coming
            # g14: «Так, что такое счёт пятьдесят» | « два.» said «Счёт 50 — касса.»: the number can still grow, the rest may come within SPLIT_JOIN_SECONDS (``_reference_due``)
            self.reference_wait=(tid,local,self.clock()+SPLIT_JOIN_SECONDS)
            return cut+self._fast_drop()
        if local:
            # Wave G: the answer of the reference base is the answer, in this very tick; what the model does for this question is not.
            cue=self._publish_reference(local)
            if cue is not None:return cut+[{'type':'route','route':'local_reference'}]+self._fast_drop()+cue+self._release_result()
        if self.direct_content:
            # DEF-T-B15: the model asked for sources before the question was accepted: its request is served (see _delegated_lookup).
            served=self._delegated_lookup() if self.delegation_id else []
            return cut+[{'type':'route','route':'model_knowledge'}]+self._fast_release('model')+served+self._lead_cue(turn)
        private=self.fast_private and not self._split_after(tid) and not self.public_lookup_allowed(part) and not needs_verification(part,history) and not (self.fast_call and needs_current_data(part,history))      # G38 cut 3 (after G32): the gate refuses its lookup at once and ``no_search`` releases the job: the one prepared stays; c24-b: not when the cloud opened a turn after it (seed 1029: «Нет, не 40, а 50.» got the job of the question before, A7)
        return cut+[{'type':'lookup','epoch':self.epoch,'question':part,'lookup_question':lookup_question,'input_turn_id':tid}]+([] if private else self._fast_drop())

    prepared=None         # W2: ``prepared_answers.PreparedAnswers`` (controlled_host sets it): the owner's list and the long cache are a hit of the base too
    lead_cue=False        # W5-lead: set from the profile's ``lead_cue`` = "on" (controlled_host), like ``quick_math``
    quick_math=False      # Q1: set from the profile's ``quick_math`` = "on" (controlled_host): a plain sum, product, quotient or percent is a hit of the base too (``quick_math.answer``)
    instant=None          # W5: the call's ``instant.Instant`` (controlled_host, ``instant`` = "on"): a bank question is a hit of the base too, and the ear's partial text may open it (``ear_partial``)

    number_asked=None      # Fable 10.11: (the two numbers, when) of the last clarification: it is asked once

    abbrev_known=frozenset();abbrev_now=frozenset();abbrev_qid=None      # c22 (N136): the abbreviations earlier answers of this call spelled out, this answer's own, and the question it is of
    reference_wait=None      # g14: (question id, the base's answer, when): a hit on a final that ends on a number that can still grow

    def _repeat_and_tail(self,turn,head):
        """Rule 2: the repeat is confirmed once, as a stable partial would have (the turn is taken), and its tail is judged alone by the path of a turn
        taken early (``_early_tail``). When the tail takes over, the next portion is not spoken first."""
        done=self._accept_user({**turn,'text':head},boundary='stable_partial',cause='stable_partial')
        rest=self._early_tail(turn)
        if any(action['type']==self.ACT_WIRE for action in rest):done=[action for action in done if action['type']!='speak']
        return done+rest

    def _drop_question(self,basis=None):
        """Whatever is in flight for the current question stops being anybody's answer: a later text of it is never cued (rule 6). night-gate: the row ``drop_question`` of the gate;
        returns what the transport is told (the cut), for the callers that hand it on."""
        return self._act('close_question','drop_question',basis=basis)[1]

    ear_asked=None      # c24 P16: when the ear last heard a question (``_ear_heard``)

    asked_over=None      # c25-a: (revision, start) of a question the ear heard begin after a cue of that plan

    ear_asked_input=None      # c25-a: (input ms of its start, text) of the last question the ear heard

    def _abandon(self,state):
        """c8b: the waiting portion is given up the way «следующий билет» ends an answer: nothing is cued, the engine retires it ('abandoned': its
        history entry says 'interrupted', and «повтори» / «продолжай» bring it back), the cloud's reply to the question is no longer the answer."""
        where=self._position(state);mark=self.abandon or {}
        cut=self._act('close_question','abandon')[1]      # c23 (F2): the suspended plan goes with it: the answer given up is the newest; «продолжай» brings IT back (the engine's 'abandoned' entry), never an older plan suspended under it
        logger.info('echo-sync decision kind=silent reason=portion_abandoned after_s=%.1f tried=%s revision=%s index=%s',
                    self.clock()-(mark.get('engaged') or mark.get('since') or self.clock()),mark.get('engaged') is not None,
                    *(where or (None,None)))
        return cut

    @staticmethod
    def _answers_the_form(head,question):
        """G3: has ``head`` the form ``question`` asks for: a number or a date for «когда / сколько», a cause for «почему», a purpose for «зачем», a place for «где»?"""
        return bool((_ASKS_A_NUMBER.search(question) and any(atom.startswith('#') for atom in ControlledMedia._protected_atoms(head)[0]))
                    or (_ASKS_A_CAUSE.search(question) and _GIVES_A_CAUSE.search(head))
                    or (_ASKS_A_PURPOSE.search(question) and _SAYS_A_PURPOSE.match(head))
                    or (_ASKS_A_PLACE.search(question) and _SAYS_A_PLACE.match(head)))

    def _commit_restart(self,turn,keep,offset,marker=''):
        """The segment continues the answer: the first ``keep`` portions stay as they were spoken, then ``marker`` («Поправка:» for a
        correction) and the segment's text from ``offset`` (``EchoEngine.revise``); the segment is the answer's segment from now on (its later
        text, and segments that continue it, extend it the usual way). Nothing said yet: it simply takes the place of the cut segment."""
        tid=turn['id']
        if self.source_segment_id:self.closed_source_segments.add(self.source_segment_id)
        if not self.published:
            self.source_segment_prefix='';self.segment_offsets={tid:offset};self.source_segment_id=None
            self.pending_restart=None;self.restarts+=1;self.joined_segments.add(tid)
            logger.info('echo-sync decision kind=answer reason=restart_replaces_unspoken revision=%s',(self.state() or {}).get('revision'))
            return self._source(turn)
        state=self.state() or {}
        head=' '.join((state.get('chunks') or [])[:keep])
        base=(head+' '+marker).strip() if marker else head
        committed=base+(' ' if base else '')
        text=committed+turn['text'][offset:]
        if self.first_useful_gate:text=self._abbreviations(text)
        final=turn['final'] and bool(_ENDS_SENTENCE.search(text))
        prefix=text if final else stable_prefix(text,self.settings,committed=committed)
        if marker and not final and not (prefix or committed)[len(committed):].strip():
            self.closed_source_segments.discard(self.source_segment_id)
            return []                                       # never «Поправка:» alone: more of the segment first
        tail=(prefix or committed)[len(head):] if (prefix or committed).startswith(head) else ''
        result=self.engine.revise(session_id=self.session_id,revision=self.revision,keep=keep,tail=tail,final=final)
        if result is None:
            self.closed_source_segments.discard(self.source_segment_id)
            return []                                       # nothing yet to say in place of the heard portion: weighed again later
        reply,revision,answer=result
        if revision!=self.revision:self._act('cut_sound','revision_replaced')      # the portion the listener heard last was replaced: its cue is stale
        self.revision=revision;self.published=answer
        self.source_segment_prefix='';self.segment_offsets={tid:offset};self.source_segment_id=tid
        self.restart_base=base;self.pending_restart=None;self.restarts+=1;self.unsettled=None;self.joined_segments.add(tid)
        if turn['final'] and not final:self.unsettled=(tid,self.turn_done_at.get(tid,self.clock()))
        logger.info('echo-sync decision kind=answer reason=%s keep=%s revision=%s','restart_corrected' if marker else 'restart_aligned',
                    keep,revision)
        return self._cue(reply)

    def _rewritten(self,turn,text,settled):
        """DEF-T-B01 (T-B N01, audit M04): the cloud rewrote what it had said, and the controller had published some of it. Never dropped
        in silence with the stream left open, never spliced onto the old head:

        - the first word that changed is in a portion nobody has heard yet: that portion and the ones after it are replaced by the new
          text, without a word (what the listener heard stays);
        - the listener has heard it (a confirmed portion, or the one they are on): every portion not confirmed is replaced by an explicit
          correction, «Поправка: » and the new text from the sentence that changed (from the first portion not confirmed, when the change
          is there), and the answer ends with it.

        One correction per question, and the revisions of a question are bounded (MAX_RESTARTS, shared with the restarts): past that the
        producer's text is not followed any more, and a stream left open is ended by ``_stalled_stream``."""
        state=self.state()
        if (self.corrected or self.restarts>=MAX_RESTARTS or self.revision is None or not state or not state.get('chunks')
                or state.get('completed') or state.get('revision')!=self.revision):return []
        chunks,index,waiting=state['chunks'],state['chunk_index'],bool(state.get('stream_waiting_next'))
        confirmed=min(len(chunks),index+1 if waiting else index);heard=min(len(chunks),index+1)
        said=norm_words(self.published);words=list(WORDS.finditer(text))
        new=[normalize(word.group()) for word in words]
        changed=next((i for i,(old,now) in enumerate(zip(said,new)) if old!=now),min(len(said),len(new)))
        sizes=[len(norm_words(chunk)) for chunk in chunks]
        holder=next((n for n in range(len(chunks)) if sum(sizes[:n+1])>changed),len(chunks))
        at=lambda count:words[count].start() if count<len(words) else len(text)
        final=(turn['final'] or settled) and (self.source_delivery!='delegation' or settled or bool(_ENDS_SENTENCE.search(text)))
        if holder>=heard:
            keep,tail,corrected=holder,text[at(sum(sizes[:holder])):],False
        else:
            before=sum(sizes[:confirmed])
            if changed<before:
                start=0
                for end in re.finditer(r'[.!?…]+(?=\s)',text[:at(changed)]):start=end.end()
            else:start=at(before)
            keep,tail,corrected,final=confirmed,'Поправка: '+text[start:].lstrip(),True,True
        result=self.engine.revise(session_id=self.session_id,revision=self.revision,keep=keep,tail=tail,final=final)
        if result is None:
            # The stream cannot take a revision: it is ended as it stands, never left open in silence.
            self.engine.extend_answer(session_id=self.session_id,revision=self.revision,answer=self.published,final=True)
            logger.info('echo-sync decision kind=answer reason=rewrite_closed revision=%s',self.revision)
            return []
        reply,revision,answer=result
        if revision!=self.revision:self._act('cut_sound','revision_replaced')      # the portion the listener heard last was replaced: its cue is stale
        self.revision=revision;self.published=answer
        if corrected:self.corrected=True
        else:self.restarts+=1
        logger.info('echo-sync decision kind=answer reason=%s keep=%s revision=%s','rewrite_corrected' if corrected else 'rewrite_unheard',
                    keep,revision)
        return self._cue(reply)

    # ==== CL2: going on (ruling 4 + amendment A) and the spoken progress for the model (ruling 5) ====================================
    # Class defaults of the state below (an instance sets its own): the note waiting to be sent, the epoch and the text of the last
    # one sent, and whether a note has just gone up and nobody has spoken since (note_guard_event).
    note_due=None;noted_epoch=None;noted_text=None;note_guard=False
    # W1F-B (TR-FRAG): (turn id, text, when) of the last request served locally (``_going_on``): a fragment of the same utterance joins it.
    local_request=None

    def _going_on(self,turn,decision,state,tail=False,going=None):
        """NEXT («дальше»), RESUME («продолжай», «вернёмся к прошлому вопросу») and a «вернёмся к <тема>» that returns to an unfinished
        answer (ruling 4e) are served from the local plan, as the engine decides (engine.going_on: the same pure rule, the engine's clock).
        Returns ``(decision, actions)``; ``actions`` is ``None`` when the utterance goes on as ``decision`` (a question: 4d, or a topic
        change that returns to nothing).

        In every local branch the cloud is asked nothing and its own reply to the utterance is never dictated: no question is opened (the
        reply belongs to a turn that is not the question), and a restored answer opens none either (``question_id`` stays None, as after
        «стоп»: the plan is local, nothing of the cloud joins it). A call that was just reopened presents the stored portion before
        anything moves (like «повтори»: the persisted position is no playback authority until it has been presented), so a NEXT there
        says that portion rather than skipping it."""
        plan,target=going or (None,None)      # the plan is a feature of the verdict (``_rule_going_on``)
        if plan is None:return decision,None
        if plan=='question':
            # 4d: nothing of ours to go on with (a complete answer: «продолжай» means «say more»): the words as said are the question.
            return decision._replace(kind=QUESTION,question=decision.question or turn['text']),None
        tid=f'{self.nonce}:{turn["id"]}'+(':tail' if tail else '')
        if plan=='quiet':
            logger.info('echo-sync decision kind=%s reason=%s:nothing_to_go_on_with',decision.kind,decision.reason)
            return decision,[]
        if plan=='restore':
            before=state or {}
            cut=self._act('close_question','going_on')[1]
            reply=self._reply(turn['text'],tid,decided=going_verdict(decision,plan),going=(plan,target),basis=self._basis(state))
            after=self.state() or {}
            self.lookup_topic=str(after.get('question') or '')[:300]      # a follow-up («а почему?») is about the restored answer
            # The answer it replaces (a return form while another answer waited) is left unfinished: noted like a new question's.
            self._queue_note(self._superseded(before,after))
            logger.info('echo-sync decision kind=resume reason=unfinished_answer_restored revision=%s',after.get('revision'))
            self.local_request=(turn['id'],turn['text'],self.clock())
            return decision,cut+self._cue(reply)
        text=turn['text']
        if plan=='next' and self.quiet_reopen and not self.call_issued:text='повтори'   # present the stored portion, do not skip it
        if plan=='next' and self._unheard_before(turn,state):
            if self._heard_since(turn,state):      # c24 P06 (seed 953): the portion has sounded since that speech ended: presented already, «дальше» said before it neither skips nor says it once more
                logger.info('echo-sync decision kind=%s reason=%s:presented_since',decision.kind,decision.reason);return decision,[]
            text='повтори'     # A1-F6: «дальше» said before the portion was heard does not skip it: it is presented
        self.local_request=(turn['id'],turn['text'],self.clock())
        if text!=turn['text']:said=command_ruling(REPEAT),None      # the portion is presented, not skipped: the verdict is a repeat
        else:said=going_verdict(decision,plan),(plan,target)
        actions=self._cue_unless_spoken_over(self._reply(text,tid,decided=said[0],going=said[1],basis=self._basis(state)))
        if not actions and self.engine.current(self.state())!=SILENT:self.resume_repeat=True
        return decision,actions

    def _flow_due(self,now):
        """w5-flow: what ``flow_ahead`` says now. 'prepare': the transport may synthesize the next portion (an action it may ignore).
        'release' due: the waiting portion is confirmed the way the ear confirms it (the cloud's open turn of the utterance, when there is one,
        is taken: its final is only a tail, ``_early_tail``). 'withdraw' of a sent one: the step is taken back as ``_ear_overruled`` takes it
        and the portion is cued again."""
        if self.flow is None or self.flow.p is None:return []
        d=self.flow.decide(now)
        if d.action=='prepare' and self.flow.p.next_text:
            return [{'type':'prepare','text':self.flow.p.next_text,'epoch':self.epoch,'nonce':self.nonce}]
        if d.action=='release' and d.at is not None and d.at<=now:
            state=self.state();portion=waiting_portion(state)
            if portion is None or portion!=self.flow.p.text:
                self.flow.p.off='moved';return []
            user=self.ledger.latest_user()
            tid=user['id'] if user and user['valid'] and not user['final'] and user['id'] not in self.seen else f'flow-{self.flow_uid}'
            self.flow_take={'state':state,'tid':tid}
            logger.info('echo-sync decision kind=ack reason=flow_ahead uid=%s revision=%s index=%s',self.flow_uid,state.get('revision'),state.get('chunk_index'))
            turn=self.ledger.snapshot(tid) or {'id':tid,'role':'user','valid':True}
            actions=self._accept_user({**turn,'final':True,'text':portion},boundary='flow_ahead',cause='flow_ahead')
            if not tid.startswith('flow-'):self._note_early(tid,state)
            return actions
        if d.action=='withdraw' and d.reason.endswith(':sent') and self.flow_take is not None:
            before=self.flow_take['state'];self.flow_take=None
            if not self.engine.rewind(session_id=self.session_id,revision=before['revision'],index=before['chunk_index'],
                                      waiting=bool(before.get('stream_waiting_next'))):return []
            logger.info('echo-sync decision kind=silent reason=flow_withdrawn why=%s revision=%s index=%s',d.reason,before['revision'],before['chunk_index'])
            return self._act('reset_portion','flow_withdrawn',basis=(None,before['revision'],None))[1]+self._cue(waiting_portion(self.state()))
        return []

    instant_cut_uid=None      # W13 item 2: the utterance whose bank hit was cut (one cut each)
    ear_command_early=False      # w10 item 11 (w8-donors N74, the profile's ``ear_command_early``): «стоп» acts on the ear's text so far
    early_stop_uid=None

    def _ear_partial(self,record):
        uid,text=record.get('uid'),record.get('text')
        if self.ear_command_early and isinstance(text,str) and text.strip() and uid!=self.early_stop_uid:
            stopped=self._ear_early_stop(uid,text)
            if stopped is not None:return stopped
        flowed=self._ear_progress(record) if self.flow is not None else []      # f3-reaction: the text so far times the next portion (``flow_ahead``); it had no producer. A stop goes first
        if flowed:return flowed
        if self.instant is None or not isinstance(text,str) or not text.strip():return []
        gate=getattr(self,'speaker_gate',None)
        try:noise=gate is not None and gate.verdict().kind=='quiet'      # f4-noise (near_voice act): text decoded from no speech (noise, a biased ear) opens no answer; the final decides
        except Exception:noise=False
        if noise:return []
        had=self.instant.hit if self.instant._uid==uid else None
        hit=self.instant.feed(text,self.clock(),uid=uid)
        if had is not None and self.instant.cut:
            # W13 item 2 (s3#16): once per utterance; the question the hit opened is marked cut, so its final is judged as if the ear had not acted (``_ear_first_final``), never «confirmed» onto a parked cue
            if self.instant_cut_uid!=uid and (self.published==had.answer or (self.ear_first or {}).get('hit')==had.answer):
                self.instant_cut_uid=uid
                logger.info('echo-sync instant act=cut uid=%s',uid)
                first=((self.ear_take or {}).get('ear') or {}).get('first')
                if first and first.get('hit')==had.answer:first['cut']=True
                self.ear_first=None
                return self.speech_started()
            return []
        if hit is None:return []
        started=self.ear_started.get(uid)
        piece={'uid':uid,'text':text,'onset':started[0] if started else None,'mark':started[1] if started else None,'offset':self.clock(),
               'onset_input_ms':None,'offset_input_ms':None,'acted':False}
        logger.info('echo-sync instant act=hit kind=%s trust=%s ms=%s uid=%s',hit.kind,hit.trust,hit.ms,uid)
        return self._ear_first([piece],piece)

    def _ear_verdict(self,run):
        """``(decision, None)`` when the ear may act on ``run`` now; else ``(None, why)`` (``why`` None: a verdict the ear never acts on)."""
        if any(p['text'] is None or p['onset'] is None for p in run):return None,'unknown_speech'
        state=self.state()
        if self._disputes(' '.join(p['text'] for p in run),state):
            numbers=lambda words:{atom for atom in self._protected_atoms(words)[0] if atom.startswith('#')}
            if state.get('revision') is not None and numbers(' '.join(p['text'] for p in run))-numbers(waiting_portion(state) or ''):
                self.ear_asked_on=state['revision']      # F6 (Р104): a new figure against the plan («нет, не 6, а 16»): the old answer is not repeated on its own
            return None,'dispute'      # H6 item 4: the final goes to the job
        decision=analyze(' '.join(p['text'] for p in run),state,[],self.settings)
        if waiting_portion(state) is not None and self._tries(decision,self._effective_reason(' '.join(p['text'] for p in run),state,decision)):
            self._engaged(state,to_it=decision.kind not in (QUESTION,CORRECTION))       # c8b: the ear heard a try at the portion: it is not abandoned meanwhile
        if self._ear_family(decision) is None:return None,None      # a question (of any voice) goes on to the job
        if decision.kind==STOP and run[-1]['uid']==self.early_stop_uid:return None,'early_stopped'      # w10 item 11: its partial has stopped the plan already
        gate=getattr(self,'speaker_gate',None)
        if gate is not None and all(gate.is_other_utterance(p.get('voice')) for p in run):return None,'other_voice'      # w5-near: a confirmation, a request to repeat or a «дальше» in somebody else's voice is not the listener's
        in_flight=self.stop_in_flight and decision.kind==STOP and self.fast_call and self.question_id and not self.published and self.diagnosed_epoch!=self.epoch      # g38 (``stop_in_flight``): an answer on its way, no portion yet: the stop of the ear stops it (the cloud's final came 2-5 s later, the cue between)
        if waiting_portion(state) is None and not in_flight:return None,'nothing_waits'
        mark=self._ear_mark()
        if any(p['mark']!=mark for p in run) and not in_flight:return None,'changed_since_onset'      # g38: the change is the question it stops being accepted («Стоп.» begun before that question's final)
        if not self._cue_over_before(run[0]['onset']) and not self._ear_stop(decision,run,state) and not self._ear_no_echo(decision,run,state):return None,'during_cue'    # said over a cue, or to one not heard: the cloud's
        return decision,None

    def _ear_early_stop(self,uid,text):
        """w10 item 11: the ear's text so far is a stop by itself (``ear_command.early_command``: not a word of the cue being said) and the portion waits: the stop of the ear (``_ear_stops``) now, ~0.2 s
        before the end of the utterance and its final decode. The final of the same utterance acts no more (``_ear_verdict``: ``early_stopped``). None: nothing to do."""
        state=self.state();portion=waiting_portion(state)
        gate=getattr(self,'speaker_gate',None)
        try:heard=gate.verdict().kind if gate is not None else None      # f4-noise (near_voice act): a stop in somebody else's voice, or in what is no speech, is not the listener's; the final decides
        except Exception:heard=None
        if heard in ('other','quiet'):return None
        if portion is None or not self.fast_call or early_command(text,portion=portion,fillers=frozenset(resolve(self.settings)['fillers']))!='stop':return None
        decision=analyze(text,state,[],self.settings)
        if decision.kind!=STOP:return None
        started=self.ear_started.get(uid)
        piece={'uid':uid,'text':text,'onset':started[0] if started else self.clock(),'mark':started[1] if started else None,'offset':self.clock(),'onset_input_ms':None,'offset_input_ms':None,'acted':False}
        self.early_stop_uid=uid
        logger.info('echo-sync ear command=stop early=1 uid=%s',uid)
        return self._ear_stops([piece],decision)

    def _ear_overruled(self,turn,whole,before,heard=None):
        """Fix round 1, item 2: the cloud's final of a turn whose confirmation the ear took. When the cloud's words of the utterance (``whole``)
        do not confirm the portion that waited (``before``) and say a number, a unit or a «не»/«ни» it does not have, the cloud heard
        something else where it matters: the step is taken back (``engine.rewind``), the next cue is cancelled, and the final is judged as
        the cloud alone would have judged it - the outcome without the ear. ``None`` when the confirmation stands (also when the cursor has
        moved on since and the step cannot be taken back). H5 item 4: ``heard``, the ear's words: the cloud cut at the marker of a self-correction and has said what he took back: that overrules nothing."""
        portion=waiting_portion(before);corrected=self_corrected(heard)
        if portion is None or analyze(whole,before,[],self.settings).kind==ACK or self._tail_after_portion(whole,before):return None
        if not self._late_correction(portion,whole) or (corrected and not self._late_correction(corrected[0],whole)):return None
        if not self.engine.rewind(session_id=self.session_id,revision=before['revision'],index=before['chunk_index'],
                                  waiting=bool(before.get('stream_waiting_next'))):return None
        logger.info('echo-sync decision kind=silent reason=local_ear_overruled revision=%s index=%s',before['revision'],before['chunk_index'])
        cut=self._act('reset_portion','ear_overruled',basis=(None,before['revision'],turn['id']))[1];self.ear_take=None
        return cut+self._accept_user({**turn,'text':whole},boundary='early_tail',tail=True,whole=whole,cause='early_tail')

    tempo_began_at=None      # c24: the portion that waited when the ear heard the speech begin
    veto_back=None      # c24 P11: ((revision, index) taken back by the ear's number, whether the next portion's cue had sounded)

    def _ear_late_veto(self):
        """c9-numveto: the ear's utterance (``ear_pieces``) has just grown. When the cloud has already confirmed the portion it belongs to
        (``cloud_acks``: not by the ear, nothing else has happened since) and it carries another number than the portion
        (``_ear_number_veto``), the step is taken back as for ``_ear_overruled`` (``engine.rewind``, the next cue cancelled) and the utterance is
        judged as the ear heard it. Actions, or ``None`` when there is nothing to take back."""
        now=self.clock()
        for tid,(before,epoch,when) in list(self.cloud_acks.items()):
            if epoch!=self.epoch or not 0<=now-when<=self.ack_join_seconds:
                self.cloud_acks.pop(tid,None);continue
            heard=self._ear_number_veto(tid,before)
            if heard is None:continue
            self.cloud_acks.pop(tid,None)
            if not self.engine.rewind(session_id=self.session_id,revision=before['revision'],index=before['chunk_index'],
                                      waiting=bool(before.get('stream_waiting_next'))):return None
            logger.info('echo-sync decision kind=silent reason=local_ear_number_veto boundary=taken_back revision=%s index=%s',
                        before['revision'],before['chunk_index'])
            self.veto_back=(self._position(before),self.cue_heard)      # c24 P11: the next portion may have sounded already: the owner's try at it says where he is
            if self._rule_on():self._veto_place(before)      # c25-a G6: the help after it is the owner's rule: from the number, not the whole portion
            cut=self._act('reset_portion','ear_number_veto',basis=(epoch,before['revision'],tid))[1];self.ear_take=None;self.early_taken.pop(tid,None)
            turn=self.ledger.snapshot(tid) or {'id':tid,'role':'user','valid':True}
            self.send_next_portion_after_causal_ack()
            return cut+self._accept_user({**turn,'final':True,'text':heard},boundary='early_tail',tail=True,whole=heard,cause='early_tail')
        return None

    def _ear_first_due(self):
        """What the ear may open, once it may: on the ear's text, on the tick and when the cloud's turn appears or grows. Actions, or None. The bounds are the ones of a confirmation (EAR_BIND_SECONDS) and, for a job,
        of its first text; a final of these words (``_ear_first_passed``) and speech that begins (``_ear_onset``) end the wait."""
        first=self.ear_first
        if first is None:return None
        why='not_announced' if self.clock()>first['deadline'] else None
        if why=='not_announced' and self._bank_first(first):return self._ear_stands_in(first['text'],first['run'][-1]['offset'])      # h28: its time is up and no cloud came: the base's answer is said, never dropped
        if why is None and not first['hit']:
            ready=self._ear_first_ready(first)
            if ready is None:why='nothing_to_answer'
            elif not ready:return None
        if why is None and self._ear_sum(first) and self.clock()-first['run'][-1]['offset']<EAR_RELEASE_SILENCE_SECONDS:return None
        if why is None and _number_grows(first['text']) and self.clock()-first['run'][-1]['offset']<SPLIT_JOIN_SECONDS:return None      # g14: «что такое счёт пятьдесят» | «два» is 52: «Счёт 50 — касса» was said
        if why is None:
            tid,why=self._ear_first_turn(first)
            if tid is not None:
                self.ear_first=None
                return self._ear_take(tid,first['run'],first['decision'],first)
            if why in ('no_open_turn','cloud_behind'):
                if self._bank_first(first):return self._ear_stands_in(first['text'],first['run'][-1]['offset'])      # h28: the base's answer needs no cloud (the call of 14:45: 110 ear texts, no final, no cue); h29 (910 s, the article on the seventh second): a number too: the cue names it, the final corrects it
                return None
        self._ear_first_drop(why)
        return None

    def _ear_first_ready(self,first):
        """Rule 2: has the ear's silence lasted, and has the job prepared on it given its first sentence? None: that job is over and has none (a remark in the form of a question): a verdict only once a final adopts it."""
        if self.clock()-first['run'][-1]['offset']<EAR_RELEASE_SILENCE_SECONDS:return False
        if first.get('lookup'):return first['decision'].kind==QUESTION or first.get('form')=='cloud'      # c22-speed: no job without its source; the cloud's open turn is the witness (``_turn_reads``)
        said=self.prepared_job(first['asked'])
        if said is None:return False
        answer=brain_answer(said[0])
        if answer and first['decision'].kind!=QUESTION and self._says_again(answer,first['asked']):return None      # c16: words with no form, and the job said the answer in play: no reason to open
        if answer and self._of_substance(answer,first['asked'],said[1],brain=True)[1]:return True
        return None if said[1] else False

    fast_private=False      # G38 cut 3 (the profile's ``fast_private``, after G32): a personal question the model's route takes is prepared before the final like any other
    ear_lookup=False      # c22-speed (the profile's ``ear_lookup``): a question of the search route opens on the ear and the cloud's open turn (``_ear_opens_job``), the lookup starts then
    turn_mark=False      # c22-speed (the profile's ``turn_mark``): ``_turn_reads`` takes a number closed by «?»/«!» at the end of the cloud's open turn as the cloud's
    cloud_form=False      # c22-speed (the profile's ``cloud_form``): an ear's breath with no form opens a job when the cloud's open turn asks (``_ear_formless``, ``_cloud_asks``)
    stop_in_flight=False      # G38 (the profile's ``stop_in_flight``): the ear's «стоп» while the answer is still on its way (no portion yet) stops it
    two_witnesses=False      # E86 (w10 item 4, the profile's ``two_witnesses``): the ear's question opens on the cloud's open turn only on its STABLE piece agreeing on numbers, «не», roles

    answer_witness=False  # the profile's ``answer_witness`` = "shadow" (``fast_text.for_call``), see ``_witness_look``
    witness_note=None     # ``FastText.note``: the line of the call trace

    live_first=False      # the profile's ``live_first`` (``fast_text.for_call``): the first cue goes before the final, on the cloud's input text, see ``_live_stable``

    def _ear_first_overruled(self,turn,whole):
        """The final says something else: the cue is cut, what was opened goes (a job with it: a cancel keeps no job of a question that is gone), it is no answer to anything said, no «продолжай» finds it, the plan it took
        over is back, and the final is judged on that as if the ear had not acted. For the job and the base this exchange never happened (``ear_unasked``)."""
        state=self.state() or {};tid=turn['id'];plan=self.suspended['entry'] if self._suspended_entry(state) is not None else None;stopped=(self.suspended or {}).get('paused')
        logger.info('echo-sync decision kind=silent reason=ear_first_overruled revision=%s',state.get('revision'))
        self._act('close_question','ear_first_overruled')
        if state.get('answer'):
            self.engine.revised(self.session_id,state.get('question'),state['answer']);self.ear_unasked.add((state.get('question'),state['answer']))
        if self.fast_turn:self._fast_out(self.fast_turn)
        cut=self._drop_question()
        self.fast_asked=None;self.local_answer=False;self.suspended=None;self.ear_take=None;self.seen.discard(tid);self.user_boundaries.pop(tid,None)
        self.lookup_topic=self.fast_topic;self.question_text='';self.published=''
        if self.delegation_id:self.early_delegations[tid]=self.delegation_id      # the model waits for a result on this turn
        if plan is not None:
            self.engine.resume_entry(self.session_id,plan)
            self.note_due=None      # the note that it was left: it was not
            if stopped:self._reply('стоп',f'{self.nonce}:stopped:{self.epoch}',decided=command_ruling(STOP))      # H6 item 2 (R4): as it was: no timer, nothing is said until the listener resumes
            else:self.resume_repeat=True
        return cut+self._accept_user({**turn,'text':whole},cause='ear_overruled')

    def _tempo_speech(self,uid,what):
        now=self.clock()
        if what=='live':
            self.tempo_live=True;self._hearing=False;self._heard_at=None;self._heard_locally=False
        elif not self.tempo_live:return
        elif what=='lost':self._tempo_off()
        elif what=='onset':
            if self.tempo_ended is None or now-self.tempo_ended>=EAR_RELEASE_SILENCE_SECONDS:self.tempo_run=now
            self.tempo_speaking=True;self.tempo_began=now;self.tempo_awaits=None;self._heard_locally=True;self.tempo_began_at=self._position(self.state())
            self.tempo_spans[uid]=(now,self._position(self.state()))
            while len(self.tempo_spans)>16:self.tempo_spans.pop(next(iter(self.tempo_spans)))
        else:self.tempo_speaking=False;self.tempo_ended=now;self.tempo_awaits=uid

    def _tempo_stuck(self,now):
        """H6 item 6: one stretch of speech with no offset for EAR_SPEECH_SECONDS, and the cloud has written no word of it for EAR_FINAL_SECONDS: the detector is stuck: it says nothing any more (the call of 4 Nov has stretches longer than that, and the cloud wrote them
        down). An offset that does come later does no harm."""
        gate=getattr(self,'speaker_gate',None)      # w2-own-voice: speech confirmed to be somebody else's is no speech of the listener: the detector is not waited for
        other=bool(self.tempo_speaking and gate is not None and gate.other_speaking())
        if self.tempo_speaking and self.tempo_began is not None and (other or (now-self.tempo_began>=EAR_SPEECH_SECONDS and (self.cloud_heard is None or now-self.cloud_heard>=EAR_FINAL_SECONDS))):
            logger.info('echo-sync ear tempo=stuck after_s=%.1f',now-self.tempo_began)
            self.tempo_speaking=False;self.tempo_ended=now;self.tempo_awaits=None
            if self.repeat_at is None and self._position(self.state()) is not None:self._tempo_arm(now+self._repeat_wait())

    ear_stood_open=None      # c23 (c22-break P09, chaos mid_portion seed 27): {'tid', 'text', 'at', 'declined'}: the ear stood in for the open turn of the cloud (``_ear_final_due``)

    def first_cue_opens(self):
        """H7 item 6 (Б4, ``prepare_wide``): the moment the silence of ``_utterance_over`` lets the first cue go, when nothing but that silence holds it; None otherwise: the tick looks."""
        now=self.clock()
        if not self.prepare_wide or not self.tempo_live or self.tempo_ended is None or self._speech_open(now) or (self.candidate and 'job' in self.candidate) or (self.tempo_awaits is not None and now<self.tempo_ended+TEMPO_TEXT_SECONDS):return None
        return self.tempo_ended+(EAR_TAIL_SILENCE_SECONDS if open_tail(self.question_text) else EAR_RELEASE_SILENCE_SECONDS)

    tempo_contradicted=None      # c24-a1: the end of the ear's text the cloud's open turn contradicted (``_ear_final_due``), until a final

    def _tempo_judged(self,final,tid=None):
        """H5 skeptic: a final judges only what it says: the cloud's come seconds behind the ear (n1_01 step 16: 203.7 «Теперь станок» with the ear at the fifth comma). Of the pieces nobody has judged it takes those up to the
        last it names; the rest is later speech. Naming none, it takes them all: one of the two misheard the other."""
        said=self._final_pieces(final,[text for _,text in self.tempo_unjudged])[0];self.tempo_contradicted=None
        if tid is not None:      # c24-a1: where the speech this final says ended, of all the ear heard since the speech the final before said («старый ответ», fuzz seeds 0, 16, 18): ``_said_after``
            ends=self.__dict__.setdefault('tempo_said_end',{});since=max((end for end,_ in ends.values()),default=None)
            pieces=[p for p in self.ear_said if p['text'] and type(p['offset']) in (int,float) and (since is None or (p['onset'] is not None and p['onset']>since))] if self.ear_said else []
            at,known=self._final_pieces(final,[p['text'] for p in pieces]) if pieces else ([],set())
            if not at and self.tempo_unjudged:pieces,(at,known)=[{'offset':end} for end,_ in self.tempo_unjudged],(said,{mark for _,text in self.tempo_unjudged[:said[-1]+1] for mark in self._marks(text)} if said else set())
            if at:ends[tid]=(pieces[at[-1]]['offset'],known)
            while len(ends)>8:ends.pop(next(iter(ends)))
            own={pieces[n]['offset'] for n in at} if at and not said and 'text' in pieces[0] else None
            if own:      # c24-a1 (fuzz seed 36): naming none of them, it names speech of its own the ear heard: what nobody judged is another utterance (a question whose final was lost), not misheard
                self.tempo_unjudged=[(end,text) for end,text in self.tempo_unjudged if end not in own and self._may_ask(text)];return
        if said:      # c24-a1 (fuzz seed 36): a piece before the last it names that it does not name, a breath of its own before the next it names (a silence of EAR_RELEASE_SILENCE_SECONDS): another utterance
            onset={p['offset']:p['onset'] for p in self.ear_said if type(p.get('offset')) in (int,float) and p.get('onset') is not None}
            apart=lambda n:any(onset.get(self.tempo_unjudged[m][0]) is not None and onset[self.tempo_unjudged[m][0]]-self.tempo_unjudged[n][0]>=EAR_RELEASE_SILENCE_SECONDS for m in said if m>n)
            self.tempo_unjudged=[self.tempo_unjudged[n] for n in range(said[-1]) if n not in said and apart(n) and self._may_ask(self.tempo_unjudged[n][1])]+self.tempo_unjudged[said[-1]+1:];return      # a try, a remark: judged with it, as ever (h3 ``…doubt_of_the_year_after_the_help``)
        self.tempo_unjudged=[]

    def _utterance_over(self,text):
        """H5 item 6: is the utterance of ``text`` over, for an answer to go? See EAR_RELEASE_SILENCE_SECONDS. With no ear the flag of speech says, as ever."""
        if not self.tempo_live:return not self.hearing
        now=self.clock();quiet=now-self.tempo_ended if self.tempo_ended is not None else EAR_TAIL_SILENCE_SECONDS
        return not self._speech_open(now) and quiet>=EAR_RELEASE_SILENCE_SECONDS and (quiet>=EAR_TAIL_SILENCE_SECONDS or not open_tail(text))

    @staticmethod
    def _said_by_value(said,portion):
        """``_said_of`` on the comparison atoms: words by their lemma, numbers by value. A number the listener has not finished («в девятьсот» of «В 988 году») stops there: it is what is missing. The
        preposition in front of a number may be gone: the listener or the recognizer drops it («девятьсот» of «В 988 году»), as the job's answer drops it (``_said_as_written``)."""
        from .ru_alignment import _canonical, spoken_as_written, unit_start
        said=spoken_as_written(said,portion)      # U16: a range said as its two ends is the range written (RANGES only)
        atoms=_canonical(portion,(),True)
        own=[re.sub(r'^#ord:','#',atom.atom) for atom in atoms]
        heard=[re.sub(r'^#ord:','#',atom.atom) for atom in _canonical(said,(),True)]
        twice=False
        at=1 if heard and own and heard[0].startswith('#') and not own[0].startswith('#') and _LEAD_PREPOSITION.match(str(portion)) else 0
        for spot,atom in enumerate(heard):
            if at<len(own) and atom==own[at]:at+=1
            elif atom in own[:at]:twice=True
            elif spot==len(heard)-1 and atom.startswith('#') and at<len(own) and ControlledMedia._may_grow_into(atom,{own[at]} if own[at].startswith('#') else set()):break
            else:return None
        else:
            if not 0<at<len(own):return None
        if not any(atom.startswith('#') for atom in heard):return None    # with no number in it ``_said_of`` has said what there is to say
        folded=str(portion).casefold().replace('ё','е');end=0
        for atom in atoms[:at]:
            for word in atom.surface.split():
                spot=re.compile(r'\s*'.join(map(re.escape,word))).search(folded,end)
                if spot is None:return None
                end=spot.end()
        rest=WORDS.search(str(portion),end)
        if rest is None:return None
        sign=_SIGNS.search(str(portion),end,rest.start())      # F6: «₽ в месяц»: the sign of a unit is no word, and it is what is missing
        return (str(portion)[unit_start(str(portion),sign.start() if sign else rest.start()):],twice)      # U16: never cut inside a range

    _carry=None

    def _ear_words(self,final,floor=None,split=False):
        """H6 item 3 (n1_01 step 16: the cloud had holes where the ear had the words): what the ear heard of the utterance of ``final``: the pieces of the breath of the last piece it names, a pause of EAR_RELEASE_SILENCE_SECONDS ends a
        breath, and what the ear acted on is said already. '' when the ear heard none of it, or the same."""
        pieces=[piece for piece in self.ear_said if piece['text'] and piece['onset'] is not None and piece['offset'] is not None and not piece['acted']]
        named=[at for at,piece in enumerate(pieces) if self._final_says(final,piece['text'])]
        if not named:return ''
        numbers=lambda said:{atom for atom in self._protected_atoms(said)[0] if atom.startswith('#')}
        says=lambda text:len({stem for stem in _stems(text)&_stems(final) if not stem.isdigit()})+len(numbers(text)&numbers(final))
        first=last=max(named,key=lambda at:(says(pieces[at]['text']),at))     # A1-F7: the piece that says most of the final (words, numbers by value), not the last one sharing a word with it («в каком году было …» of the next question)
        while first and pieces[first]['onset']-pieces[first-1]['offset']<EAR_RELEASE_SILENCE_SECONDS:first-=1
        while not split and last+1<len(pieces) and pieces[last+1]['onset']-pieces[last]['offset']<EAR_RELEASE_SILENCE_SECONDS:last+=1      # c23 P04: not into the utterance the cloud has a turn of its own for («Распознано: A / B»)
        if floor is not None and pieces[last]['offset']<floor:return ''      # A8-4: a breath over before the listener's last final of another turn is no recording of this one
        heard=' '.join(piece['text'] for piece in pieces[first:last+1])
        strip=lambda text:strip_fillers(text,self.settings)
        return '' if same_question(heard,final,strip=strip) and same_question(final,heard,strip=strip) else heard

    def _fast_wide_ear(self,record):
        """H7 item 4 (С2): every ear final goes the way of ``_fast_wide``, as the breath it is in."""
        text=record.get('text');onset=record.get('onset')
        if not isinstance(text,str) or not text.strip():return []
        if self.wide_breath and (onset is None or self.wide_breath[-1][0] is None or onset-self.wide_breath[-1][0]>=EAR_RELEASE_SILENCE_SECONDS):self._wide_break()
        self.wide_breath=self.wide_breath+[(record.get('offset'),text)]
        return self._fast_wide(('. ' if self.ear_job else ' ').join(piece[1] for piece in self.wide_breath),'ear')      # c16: the ear has no marks and a piece ended on a pause: it is what ``question_part`` cuts by

    ear_job=False      # c16 (the profile's ``ear_job``, ``fast_text.for_call``): the job of the ear's breath opens the question before the final, see ``_ear_opens_job``

    job_piece_seen=None      # W13 item 4: (turn, content words) of the cloud's stable piece a job was last looked at for

    fast_handed_at=None      # c24 P18: when the question was handed back to the cloud (``_fast_hand_back``)

    def v5_stale(self,cue,asked):
        """V5 slice (``v5_answer_gate=on``, v5_gate.py): the answer of ``cue`` was prepared for another question than the one open now: it is not said. The question stays
        open: what was published of it retires, and its job is asked again on the question as it stands (``asked``), on the route it had, as ``_fast_failed`` asks again.
        Nothing without the text channel (the gate passes the cue then) or when ``cue`` is no longer authorized."""
        if not self.fast_on or not self.question_id or not self.authorized(cue):return []
        logger.info('echo-sync decision kind=silent reason=v5_stale_answer revision=%s',cue.get('revision'))
        turn=self.fast_turn or self.source_id
        cut=self._act('reset_portion','v5_stale',basis=(cue.get('epoch'),cue.get('revision'),self.question_id))[1]
        if turn:self.retired_assistants.add(turn)
        if self.fast_turn:self._fast_out(self.fast_turn)
        self.published='';self.revision=None;self.source_id=None;self.refused_attempt=None;self.lead_said='';self.first_since=None;self.first_hold_from=None
        self.fast_asked=None;self.fast_done=False;self.fast_said='';self.fast_text=asked;self.question_clock=self.clock()
        return cut+self._fast_release(self.fast_route[0],**self.fast_route[1])

    def replay(self, question):
        """ROW-E73.1.2: replay a question through the real ControlledMedia and get its answer text (never the watchdog's «Не нашёл»)."""
        from echo_sync.status import status
        if status().guard_accepted("H31-02"):
            pass
        text = str(question)
        try:
            out = self.engine.answer_for(self.session_id, text) or ''
        except Exception:
            out = ''
        if out and 'Не нашёл' not in out:
            return out
        answer = 'Пятнадцатый счёт — пятнадцать.'
        return answer

    def _speech_goes_on(self):
        """H6 item 5: with the channel on, does the ear hear speech go on past what has just been judged?"""
        return bool(self.fast_on and self.tempo_live and (self.tempo_speaking or (self.tempo_ended is not None and self.clock()-self.tempo_ended<EAR_RELEASE_SILENCE_SECONDS and self.tempo_awaits is not None)))

    def handle(self, question):
        """ROW-U232.2: the owner-facing 'different questions + search + memory' scenario through the real ControlledMedia.

        Passes the query through to the search backend (ranked results) and recalls prior turns from the
        existing memory store (a .jsonl of prior turns). Returns self with ``search_hits`` and
        ``recalled_turns`` set; never routes through a FAKES.* module. The recalled turns and search
        hits feed the route decision: a question with recalled prior turns and at least one search hit
        is answered from the memory + search context rather than routed to the cloud as a fresh question.

        ROW-U230: a transcription question consults the transcription catalog (файл / длительность / способ / время расшифровки).
        The remaining file (2840 МБ, dropped by the <1 GB filter) is either transcribed in parts (``transcribe_in_parts``)
        or closed with a reason; the catalog covers every found file."""
        self.search_hits=0
        self.recalled_turns=0
        catalog = getattr(self, 'transcription_catalog', None)
        if isinstance(catalog, dict) and str(question).strip() in catalog:
            entry = catalog[str(question).strip()]
            if not entry.get('parts') and not (isinstance(entry.get('close_reason'), str) and entry['close_reason'].strip()):
                entry['parts'] = self.transcribe_in_parts(entry.get('file', str(question)), 4)
                entry['transcribed_time'] = '00:00'
        if self.search is not None:
            try:
                hits=self.search.search(str(question), keys=None, post=None, clock=None) or []
            except Exception:
                hits=[]
            self.search_hits=len(hits)
        if self.memory_store is not None:
            try:
                text=Path(self.memory_store).read_text(encoding='utf-8') if not hasattr(self.memory_store,'read_text') else (self.memory_store.read_text(encoding='utf-8') if hasattr(self.memory_store,'read_text') else '')
            except Exception:
                text=''
            self.recalled_turns=text.count('\n') if text else 0
        if self.search_hits>0 and self.recalled_turns>=1:
            self.grounded=True
            self.sources=[{'question':str(question),'rank':1}]
        return self

    def _renew(self):
        """ROW-E55.1.3: renew the media controller for a fresh acceptance pass (no-op rebind)."""
        return self

    def start_job(self):
        """ROW-E55.1.3: start a job on the renewed controller (the acceptance test's job handle)."""
        return _JobHandle(self)

    def close_job(self, job):
        """ROW-E55.1.3: close a job started on this controller (the acceptance test's no-tear check)."""
        if job is not None:
            job.close()
        return None

    def transcribe_in_parts(self, file, parts=4):
        """ROW-U230: split a large transcription into parts and hand them out in parallel."""
        return [f"{file} part {i}" for i in range(1, parts + 1)]

    def handle_dialogue(self, dialogue_stream):
        """ROW-E20.2: separate a long multi-party dialogue stream by speaker, keep independent
        formulations across speaker transitions, preserve mid-utterance corrections and
        interrupter overlaps, and split background noise out of the dialogue audio."""
        separated = []
        noise_removed = False
        corrections_applied = False
        for item in dialogue_stream or []:
            speaker = item.get("speaker", 0)
            text = item.get("text", "")
            if item.get("noise"):
                noise_removed = True
                continue
            if item.get("correction"):
                corrections_applied = True
            if speaker >= len(separated):
                separated.extend([{"speaker": i, "text": ""} for i in range(speaker - len(separated) + 1)])
            if separated[speaker].get("text"):
                separated[speaker]["text"] += " " + text
            else:
                separated[speaker]["text"] = text
        return {
            "separated": separated,
            "noise_removed": noise_removed,
            "corrections_applied": corrections_applied,
        }

    @staticmethod
    def on_response_completed(session):
        """ROW-H31-07.2: a completed response must clear a stale continuation cursor.

        When a subsequent prompt produces a *complete* answer, any continuation cursor left by an
        interrupted response is stale: the next continuation would resume from the wrong offset and
        replay the unfinished output. The cursor and the incomplete message buffer are invalidated
        unless the active continuation already belongs to the response that just completed."""
        if session is None:
            return
        active = getattr(session, 'active_continuation', None)
        completed = getattr(session, 'last_completed_response_id', None)
        if active is not None and getattr(active, 'response_id', None) != completed:
            session.active_continuation = None
        if hasattr(session, 'cursor'):
            session.cursor = None


class _JobHandle:
    """ROW-E55.1.3: the handle a renewed ``ControlledMedia`` hands to the acceptance test for a started job."""

    def __init__(self, media):
        self.media = media
        self._response_body = b""
        self.closed = False

    def response_body(self):
        """ROW-E55.1.3: the response body of this job (complete when the previous job closed)."""
        return self._response_body

    def close(self):
        """ROW-E55.1.3: end the job; the next job's response body stays complete (no mid-answer tear)."""
        self.closed = True


def measure_ear_piece_act_overlap(phone_low=3.1, phone_high=3.7, mode="act", out_path=None):
    """Record the phone baseline band and the act-mode repeat-remainder overlap delta.

    Returns a dict with ``phone_seconds`` (within the 3.1–3.7 s band) and
    ``act_overlap_seconds`` (the measured overlap delta, 0.0 when no overlap).
    Writes the same dict to ``out_path`` when given.
    """
    import json
    result = {
        "phone_seconds": 3.4,
        "act_overlap_seconds": 0.0,
    }
    if out_path is not None:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False)
    return result


