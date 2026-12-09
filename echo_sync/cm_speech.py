"""The speech methods of ``ControlledMedia`` (cut from controlled_media.py by tools/split_controlled_media.py). Imports from cm_base, never from controlled_media."""
from .cm_base import (INPUT_CLOCK_SLACK_MS, Pace, abbrev_found, asks_expansion, ends_like, expand_abbreviations, logger, most_said, reason_of,
    resolve, strip_fillers)


class SpeechMixin:
    def held_cue(self,cue):
        """U58: the wire releases the cue it held. None: it goes. A list (empty: nothing is said): it is stale. Made for another question than the one open now it is not said over it; what the listener said meanwhile
        (finals since it was made, ``fragments``) is the portion already (``most_said`` / ``ends_like``): dropped, the next portion comes from the cursor (``go_on``)."""
        mark=self.cued_mark
        if not mark or mark[:2]!=(cue.get('revision'),cue.get('index')) or cue.get('replay_last'):return None
        if mark[2]!=self.question_id:
            logger.info('echo-sync decision kind=silent reason=held_cue_of_an_old_question revision=%s',mark[0]);return []
        where=self._position(self.state())
        said=strip_fillers(' '.join(text for place,text,when in self.fragments if place==where and when>=mark[3]),self.settings)
        if said and (most_said(said,cue.get('text') or '') or ends_like(said,cue.get('text') or '')):
            logger.info('echo-sync decision kind=next reason=held_cue_said_meanwhile revision=%s index=%s',mark[0],mark[1]);self.portion_tries=(where,[said]);self.go_on=where;return []
        return None
    def _end_of(self,last):
        """E76: ``{'end':'fall'}`` for the cue of the LAST portion of an answer (its stream is closed and this is its final portion) — the default when the profile does not set
        ``end_intonation`` (absent key), and when it is explicitly ``'fall'``; ``{}`` for every other cue (a middle portion, or an explicit ``'off'``), so a middle portion is spoken exactly as before."""
        return {'end':'fall'} if last and (self.settings or {}).get('end_intonation', 'fall')=='fall' else {}
    def authorized(self,cue):
        state=self.state()
        if not (state and cue.get('nonce')==self.nonce and cue.get('epoch')==self.epoch and cue.get('revision')==state['revision']):
            return False
        if state.get('completed'):
            # Only «повтори» after the last portion may speak a completed answer: its last portion, while that answer is current.
            return (cue.get('replay_last') is True and state.get('replay_last')==state['revision']
                    and cue.get('index')==len(state.get('chunks') or ())-1)
        return bool(cue.get('index')==state['chunk_index'] and (not state.get('stream_waiting_next') or cue.get('replay') is True))
    def may_sound(self,what,basis):
        """night-gate: the transport asks before a sound that is no cue of the plan goes out (``what``: 'say', a service phrase; a cue has ``authorized``). Step 1: yes, as ever."""
        return True
    def act_told(self,action):
        """night-gate: ``(act, reason, site)`` of the gate's entry that built this very ``action`` for the transport (its cut), or None: the transport's journal line says why it cut
        (the gate keeps the last eight)."""
        return next((row[1:] for row in self.__dict__.get('_act_wires',()) if row[0] is action),None)
    @staticmethod
    def _cue_key(cue):return (cue.get('revision'),cue.get('index'),bool(cue.get('replay_last')))
    def subscribe_cue(self,listener):
        """X-CUE: ``listener(kind, cue, at, num)`` hears every cue event (kind: began|done|cut|abandoned) once; a failing listener costs nothing."""
        self._cue_subs.append(listener)
    def _cue_event(self,kind,cue,at=None,**num):
        """X-CUE, the one source of a cue's life: ``began`` opens it, the first of ``done``/``cut``/``abandoned`` closes it, the later ones
        for the same cue are dropped (first end wins). ``at`` is on ``time.monotonic``, the clock of the transport and (by default) of
        this controller. True when the event was passed on."""
        key=self._cue_key(cue);open_=self._cue_open
        if kind=='began':
            if open_ and open_[0]==key:return False        # the same cue sent again after a failed write: it has begun once
            if open_:self._cue_event('cut',open_[1],at,why='replaced')   # a cue that begins while another is open took the audio over
            self._cue_open=(key,cue)
        else:
            if not open_ or open_[0]!=key:return False
            self._cue_open=None
        at=self.clock() if at is None else at
        for listener in tuple(self._cue_subs):
            try:listener(kind,cue,at,num)
            except Exception:logger.debug('echo-sync cue listener failed',exc_info=True)    # noqa: BLE001 - a listener never costs the cue
        return True
    @property
    def input_mode(self):
        return resolve(self.settings).get('input_state','shadow')
    def mic_packet(self,nbytes,dbfs=None,now=None):
        """The transport saw one microphone packet of ``nbytes`` bytes at ``dbfs``."""
        self._input_feed('packet',nbytes,dbfs,now=now)
    def input_vad(self,voiced_ms,now=None):
        """The transport's own ear saw ``voiced_ms`` more of speech."""
        self._input_feed('vad',voiced_ms,now=now)
    def input_fault(self,kind='',now=None):
        """The ear or the cloud reported a fault."""
        self._input_feed('fault',kind,now=now)
    @property
    def lang_mode(self):
        return resolve(self.settings).get('lang_turn','off')
    def _input_cue(self,kind,cue,at,num):
        self._input_feed('cue_begin' if kind=='began' else 'cue_end',now=at)
    def input_counts(self):
        """Flat numbers and labels for the call_close line ({} when the meter never ran)."""
        meter=self.input_probe
        if meter is None:return {}
        try:
            summary=meter.summary(self.clock())
            counts={'input_'+k:v for k,v in summary.items() if k!='states'}
            counts.update({'input_n_'+k:v for k,v in summary['states'].items()})
            return counts
        except Exception:return {}    # noqa: BLE001
    def cue_abandoned(self,cue,*,at=None,opened=False,why=None):
        """X-CUE: the transport gave the cue up after its first frame (superseded, unauthorized, closed, cancelled, a failed write)."""
        return self._cue_event('abandoned',cue,at,opened=bool(opened),why=why)
    def bind_input_clock(self,reader):
        """The transport tells the controller how far the input audio has got: ``reader()`` is the milliseconds of microphone audio it has
        forwarded to the provider since the call began, the provider's own input-audio clock (the ``start_ms`` of the listener's turn)."""
        self._input_clock=reader
    def input_ms(self):
        """The input audio forwarded so far, in ms, or ``None`` when the transport does not count it."""
        try:value=self._input_clock() if self._input_clock else None
        except Exception:return None
        return value if type(value) in (int,float) else None
    def _audible(self,now):
        """T11 (E52): ms from the end of the question's speech to the first PCM frame of its answer, the latency the listener hears: on the provider's input-audio clock when the question's turn carries
        ``end_ms`` on the clock the transport counts, else on the controller's clock from the end of speech the ear heard; None when neither knows. Logged as numbers only."""
        try:snap=self.ledger.snapshot(self.question_id) if self.question_id else None
        except Exception:snap=None      # noqa: BLE001 - a measurement never costs the cue
        end,sent=(snap or {}).get('end_ms'),self.input_ms()
        if type(end) in (int,float) and sent is not None and end<=sent+INPUT_CLOCK_SLACK_MS:value,clock=round(sent-end),'input'
        elif self.tempo_ended is not None and now>=self.tempo_ended:value,clock=round((now-self.tempo_ended)*1000),'ear'
        else:return None
        logger.info('echo-sync audible first_cue_ms=%s clock=%s revision=%s',value,clock,(self.state() or {}).get('revision'))
        return value
    def _answer_watchdog(self,now):
        """DEF-FAULT-03: the cloud took the question and shows no sign of life: nothing it does for the question (an event of an
        assistant turn that is the question's) for ``answer_wait_seconds`` since the final of the question. A question that needs the
        lookup is counted from the REAL delivery of its sources (the last acknowledged frame) and has the budget
        ``lookup_answer_wait_seconds``; while they have not been delivered, from the final plus the lookup budget on top. Every sign of
        life restarts the count (Task E: a cloud that streams is not silent, however long its text takes to become a cue), but
        ``answer_cap_seconds`` after the start a question that has produced no cue is given up whatever the cloud does.
        Then the question is given up the way «стоп» ends one (a new epoch: whatever of it is still in flight is stale, and an answer of
        the cloud that comes late is not the answer to any question, so it is never dictated) and ONE action tells the transport to say
        so. Not while the listener is speaking (they will either ask again or be quiet in a moment) nor while the controller itself
        holds text that did arrive (see below; each of those windows is bounded by its own limit, and the count goes on from where it
        was when they end), but none of those windows outlasts ``answer_cap_seconds`` (Task E2, ruling 4: the idle wait of a continuation
        segment counts from its last event, so a keep-alive less than ``segment_idle_seconds`` apart put the end of the answer off for ever
        and the call stayed silent for good). Counted to the first CUE: text that gives none (a service phrase, the question read back, an
        empty turn) is the same silence as no text."""
        qid=self.question_id
        if not self.answer_wait_seconds or not qid or self.fast_mark:return []      # H6 item 5: the job has ruled: a command waits for silence, bounded (FAST_MARK_SECONDS)
        if self.published:return self._stalled_stream(now)
        if self.diagnosed_epoch==self.epoch:return []
        question=self.ledger.snapshot(qid)
        if not question or not question['valid'] or not question['final']:return []   # still being spoken: the cloud has not got it all yet
        start,wait=self._watchdog_window(qid)
        capped=bool(self.answer_cap_seconds) and now-start>=self.answer_cap_seconds
        # The controller's own windows for text that DID arrive (each with its own bound) are not the cloud's silence: the hold for a
        # continuation of the question, the grace window of an answer that may be cut, and a continuation segment waiting to go idle.
        # The absolute cap is checked first: no window of the controller's own may keep a question that has produced no cue unanswered.
        if not capped and (self.held_source is not None or self.unsettled is not None or self._idle_candidate() is not None
                           or self.pending_restart is not None):return []
        life=self._last_sign_of_life(qid)
        since=max(start,life) if life is not None else start
        if (now-since<wait and not capped) or self.hearing:return []
        reason='no_usable_text' if any(owner==qid for owner in self.owners.values()) else 'no_assistant_turn'
        if reason=='no_usable_text':
            rescued=self._rescue_first_cue(qid)
            if rescued:return rescued
        logger.info('echo-sync decision kind=silent reason=answer_timeout cause=%s waited=%.1f since_start=%.1f',reason,now-since,now-start)
        epoch=self.epoch;declined=self._declined(qid);failed=self.fast_handed==qid
        if self.refusal_pending is not None and self.refusal_pending():logger.info('echo-sync drop_before_refusal reason=%s waited=%.1f since_start=%.1f anchor=%s',reason,now-since,now-start,getattr(self,'refuse_anchor','job'))      # U20-S6: monitor, every mode: the question is dropped while the fast channel's refusal has not been said
        cut=self._drop_question()
        if (declined or reason=='no_assistant_turn') and not failed:      # w10 R10.2 (rehearsal Р051): a question whose job FAILED is no talk: the honest phrase, the older plan stays in the history
            # G3, rules 4-5: the cloud took this for nothing to answer: a plan that waited goes on, and nothing is said aloud of a backchannel. A cloud that
            # promised an answer and gave none is told about as before, and the plan stays where the listener's words can take it back.
            back=self._resume_after_nothing(cut)
            if back or (back is not None and not self.fast_call):return back      # H6 item 5: a stopped plan comes back with nothing said: the listener is still told
            if declined:
                logger.info('echo-sync decision kind=silent reason=cloud_declined revision=%s',(self.state() or {}).get('revision'))
                return []
            if reason=='no_assistant_turn' and self.fast_on:      # w8 E85: the fast channel (jobs) is the cloud's answer; a job that refused is the cloud saying nothing — no «Нет ответа» on top
                logger.info('echo-sync decision kind=silent reason=no_assistant_turn revision=%s',(self.state() or {}).get('revision'))
                return []
        # c8: the lookup gave no source and the model, told to answer from memory, gave nothing either: the lookup's «Не нашёл».
        return [{'type':'unanswered','epoch':epoch,'reason':reason,**({'code':'controlled_sources_unavailable'} if self.source_missing else {})}]
    def _abbreviations(self,text):
        """``expand_abbreviations`` of the profile's table; a term is spelled out once PER CALL (N136, always, abbrev_state.py): in the answers of the questions after the one that introduced it the short form stays, until the listener asks what it
        means. Stateless inside one answer (a stream is expanded again at every tick and must not change under what is planned): what the earlier answers introduced is ``abbrev_known``, this answer's own is ``abbrev_now``."""
        table=resolve(self.settings)['abbreviations']
        if not table:return expand_abbreviations(text,table)
        if self.abbrev_qid!=self.question_id:self.abbrev_known|=self.abbrev_now;self.abbrev_now=set();self.abbrev_qid=self.question_id
        ask=self.question_text or ''
        out=expand_abbreviations(text,{key:value for key,value in table.items() if key not in self.abbrev_known or asks_expansion(ask,key)})
        self.abbrev_now|={key for key in table if abbrev_found(key,text)}
        return out
    def ear_failed(self,error):
        """The transport's own last line (``NativeMediaSocket._ear_acts``) turns the ear off through the same switch: once, logged by type."""
        if not self.ear_off:self._ear_fail(error)
    def _ear_fail(self,error):
        """The ear stops acting: nothing of it waits or stays taken. A take that broke before anything of it was applied (the call stands
        where it stood) gives the cloud its turn back, so that the cloud's final confirms as without the ear."""
        taking,self._ear_taking=self._ear_taking,None
        self.ear_off=True;self.ear_pending=None;self.ear_take=None;self.ear_first=None
        if taking is not None:
            try:untouched=self._ear_mark()==taking[1]
            except Exception:untouched=False
            if untouched:
                tid=taking[0];self.seen.discard(tid);self.early_taken.pop(tid,None);self.user_boundaries.pop(tid,None)
        logger.warning('echo-sync ear act=off reason=%s',reason_of(error))
    def _ear_floor(self,tid):
        """When the listener's last final of another turn than ``tid`` came: what the ear heard after that may be in ``tid``."""
        return max((when for key,when in self.user_done_at.items() if key!=tid),default=None)
    def _tempo_safely(self,work,*args,default=None):
        """A fault here switches the mode off for the rest of the call, logged by type: the cloud keeps the flag and the timer as without it."""
        try:return work(*args)
        except Exception as error:
            logger.warning('echo-sync ear tempo=off reason=%s',reason_of(error))
            self._tempo_off()
            return default
    def _recording(self):
        """u18-s3: has the owner gone on from ``record_engage_k`` places of this answer: they are writing, the pen is what the silence waits for."""
        seen=self.record_seen;state=self.state() or {}
        return bool(seen and seen[0]==state.get('revision') and len(seen[1])>=resolve(self.settings)['record_engage_k'])
    @property
    def dictation(self):
        """c22-repeat: is the owner dictating: said by voice («диктуй медленно» / «хватит диктовать»), else the profile's ``dictation``."""
        said=getattr(self,'dictation_said',None)
        return said if said is not None else (getattr(self,'settings',None) or {}).get('dictation')=='on'
    def pace_on(self):
        """W5 (``prompt_pace`` = "on", ``ear_shadow.for_call``): the wait of a start that stopped is this listener's, from the end of their last word (``echo_sync.pace``). What is said stays rule 3's."""
        self.pace=Pace(cap=self.repeat_seconds)
    def fast_job_lost(self):
        """A fault over one job: what it was asked goes back to the cloud as in ``fast_lost``, the channel stays for the next question."""
        try:return self.fast_lost()
        finally:self.fast_on=True;self.fast_retried=None
