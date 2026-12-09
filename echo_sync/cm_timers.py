"""The timers methods of ``ControlledMedia`` (cut from controlled_media.py by tools/split_controlled_media.py). Imports from cm_base, never from controlled_media."""
from .cm_base import (CONVERSATION_GAP_S, CUE_SYNTHESIS_SECONDS, MAP_ROWS, NO_ANOTHER, SILENT, Stamped, TEMPO_HOLD_SECONDS, UNANSWERED_SECONDS,
    WRONG_REPEAT_SECONDS, conversation_map, reconnect_note, record_on, resolve, waiting_portion)


class TimersMixin:
    def _arm(self,at):
        """U94.5 (U40): the ONE writer of ``repeat_at``, the moment the silence timer runs to (None: no timer). The slot is ``Stamped``: the reply token it is armed under is the owner's of that moment, and ``_repeat_gate`` drops
        it when the question moved on. Every other method asks here; the AST count in tests/test_m5_tick.py holds the number of writes elsewhere to what is still to be moved."""
        self.repeat_at=at
    def begin_call(self):
        """``_begin_call``; then M1-e2: the start of the conversation the memory counts from (``memory_began``, the engine's clock). ``call_began`` is decided by the age of the last
        portion spoken; the memory goes on with the conversation when the line came back within CONVERSATION_GAP_S of the last thing the ledger holds (said, answered, played)."""
        self.call_open()
        try:return self._begin_call()
        finally:
            self._convo_ans=None      # U94.9: один список сброса — новый звонок начинает цепочку ответов ledger заново
            if self.convo is not None:self.memory_began=self.convo.conversation(self.call_began,CONVERSATION_GAP_S)
    def _age_of(self,state):
        """Seconds since the portion of ``state`` was last spoken (the engine's clock); ``None`` when the state does not say."""
        at=state.get('issued_at')
        if type(at) not in (int,float):
            index,history=state.get('entry'),state.get('history')
            entry=history[index] if type(index) is int and isinstance(history,list) and 0<=index<len(history) else None
            at=entry.get('at') if isinstance(entry,dict) else None
        return self.engine.clock()-at if type(at) in (int,float) else None
    def _cue(self,text,first=False):
        """``first``: the first cue of an answer: H5 item 2, ``first_cue_held``."""
        if not text or text==SILENT:return []
        self.said_lately.append(text);self.cue_log.append((self.clock(),text))
        self.call_issued=True;self.cue_outstanding=True
        state=self.state();self._arm(None);self.resume_repeat=False;self.tempo_hold=None
        now=self.clock();self.cued_mark=(state.get('revision'),state.get('chunk_index'),self.question_id,now);self.cue_window=[now,now+CUE_SYNTHESIS_SECONDS+self._spoken_estimate(state)+self.cue_tail_seconds]
        self.cue_heard=False;self.cue_input_ms=None   # nothing of it is audible until the transport reports the first frame
        # ``replay``: spoken again at the live frontier of a streaming answer (the listener has confirmed all the text there is and
        # asks to hear the last portion once more): the frontier waits, and that must not make this one cue unauthorized.
        if state.get('completed') and state.get('replay_last')==state['revision'] and state.get('chunks'):
            # «Повтори» after the last portion (engine: repeat_of_the_last_portion): the last portion once more.
            return [{'type':'speak','text':text,'epoch':self.epoch,'nonce':self.nonce,
                     'revision':state['revision'],'index':len(state['chunks'])-1,'replay':False,'replay_last':True,**({'first':True} if first and self.tempo_live else {}),**self._end_of(True)}]
        if self.flow is not None:
            chunks=state.get('chunks') or [];index=state.get('chunk_index')
            nxt=chunks[index+1] if type(index) is int and index+1<len(chunks) else None
            self.flow.cue(text if text==waiting_portion(state) else '',nxt if text==waiting_portion(state) else None,now)
        return [{'type':'speak','text':text,'epoch':self.epoch,'nonce':self.nonce,
                 'revision':state['revision'],'index':state['chunk_index'],'replay':bool(state.get('stream_waiting_next')),**({'first':True} if first and self.tempo_live else {}),
                 **self._end_of(not state.get('streaming') and state['chunk_index']==len(state.get('chunks') or ())-1)}]
    def timers_snapshot(self):
        """U20-S4: every Stamped slot as ``name -> (value, token it was armed under)``."""
        return {n:(getattr(self,n),d.stamp(self)) for n,d in vars(type(self)).items() if isinstance(d,Stamped)}
    def _cue_playing(self,now):
        """Is a cue still being played, as far as anybody knows? Not after the window it can last in has closed: a cue whose end
        was never reported (a diagnostic took the audio over) must not look like one in flight for ever."""
        return self.cue_outstanding and self.cue_window is not None and now<=self.cue_window[1]
    def _spoken_estimate(self,state=None):
        syllables=(state or self.state() or {}).get('issued_syl')
        return (syllables if isinstance(syllables,(int,float)) else 0)*resolve(self.settings)['sec_per_syllable']
    def _rule_no_to_the_cue(self,c):
        if not c.tail and not c.utterance and self._no_to_the_cue(c.text,self.tempo_began if self.tempo_began is not None else self.clock(),c.state):      # c25-a: the model is asked for another answer to the question in play
            self._no_taken(c.state);c.text=c.text + ". " + NO_ANOTHER;c.turn={**c.turn,'text':c.text};c.spoke('no_to_the_cue')
    def reconnect_notes(self):
        """Ruling 5b: the transport has just opened the cloud session of a call. When this session's map holds entries newer than
        ``resume_window_s`` (the newest MAP_ROWS of them; a stale one is never sent: the phone's session id is the same constant every
        day), one quiet note tells the model what was said and what was not. ``[]`` or ``[{'type': 'note', 'kind': 'reconnect', ...}]``."""
        cfg=resolve(self.settings)
        if cfg['progress_notes']!='on':return []
        text=reconnect_note(conversation_map(self.state(),now=self.engine.clock(),limit=MAP_ROWS,window_s=cfg['resume_window_s']))
        if not text:return []
        self.note_guard=True
        return [{'type':'note','kind':'reconnect','epoch':self.epoch,'text':text}]
    def _tempo_off(self):
        """The ear is gone: nobody will tell the end of what it was hearing, so a portion that waits gets its timer here."""
        self.tempo_live=False;self.tempo_speaking=False;self.tempo_awaits=None;self.tempo_hold=None
        if self.repeat_at is None:self._tempo_arm(self.clock()+self.repeat_seconds)
    @property
    def auto_repeats(self):
        return self._auto_repeats
    @auto_repeats.setter
    def auto_repeats(self,value):
        """x-cap: the count of silent repeats of the portion. Zero is the owner being heard: it zeroes the answer's count and the unplaced flag with it; a new portion zeroes only its own (``_auto_repeats``)."""
        self._auto_repeats=value
        if not value:self.answer_repeats=0;self.unconfirmed_repeats=0;self.unplaced=False
    def _record_tools(self):
        """u18-s4: do the tools of writing (the pen's wait, the pause, ``written_to``, the learning of the owner's tempo) run: with ``record_mode`` off as before (dictation said or set), with ``earned`` only in the record state."""
        return self._recording() if record_on(resolve(self.settings)['record_mode']) else self.dictation
    def _tempo_arm(self,at):
        """The silence timer runs to ``at``, unless a cue is being said (its end arms it) or nothing waits."""
        if not self._cue_playing(self.clock()) and self._position(self.state()) is not None:self._arm(at)
    def _tempo_resume(self,now):
        """The final of a try, on the tick (``resume_repeat``): it ends a hold and never puts a running timer off; a wrong repeat has its second as ever. The wait counts from the end of the speech the
        hold was for, not from a transcript that came seconds after it."""
        hold,self.tempo_hold=self.tempo_hold,None
        ended=hold[1] if hold else self.tempo_ended if self.ear_job and self.tempo_ended is not None else now      # c16: the speech ended where the ear heard it end, with a hold or without (c15-cand-f: «и родам» 3.9 s, the number repeated wrong 3.4 s)
        due=(max(now,ended+WRONG_REPEAT_SECONDS) if self.ear_job else now+WRONG_REPEAT_SECONDS) if self.said_wrong else max(now,ended+self._repeat_wait())
        self._tempo_arm(due if self.repeat_at is None else min(self.repeat_at,due))
    def first_cue_held(self):
        """H5 item 2 (n1_01 step 16: the job's answer to the question before was cued 6 s before the end of the next one): may the first cue of an answer not start yet? While the ear hears speech, whatever
        ONSET_HOLD_MAX_S gives another cue, and until that speech has been judged: its text, its final, the job on it. A new question takes the cue with it. A lost text or final have their bounds, and speech
        that goes on for ever the cap of a question with no cue (R2.5: no hold without a bound)."""
        return self._tempo_safely(self._first_held,default=False)
    def _tempo_unheard(self,now):
        """Has speech with content ended that no final has said yet? Bounded: a lost final must not silence the call."""
        if self.tempo_contradicted is not None and now<self.tempo_contradicted+TEMPO_HOLD_SECONDS:return True      # c24-a1: the ear's text the cloud's open turn contradicted waits for that final, within the same bound
        self._ear_jobs_declined()
        return bool(self.tempo_unjudged) and now<self.tempo_unjudged[-1][0]+TEMPO_HOLD_SECONDS
    def fast_exchanges(self):
        """The answers of this call so far, as history entries: an earlier call's are no context (the phone's session is one constant, see ``begin_call``)."""
        floor=self.call_began
        answered=[entry for entry in (self.state() or {}).get('history') or () if isinstance(entry,dict) and entry.get('answer') and (entry.get('question'),entry.get('answer')) not in self.ear_unasked
                  and (floor is None or not isinstance(entry.get('at'),(int,float)) or entry['at']>=floor)]
        # ROOT-2 (the call of 09.11 20:51): what was said and declined since the last answer follows them, marked ``unanswered``: a test question read with its options
        # and then «и что выбрать?» is one question in two breaths, and the job of the second one saw nothing of the first
        now=self.engine.clock()
        self.unanswered=[row for row in self.unanswered if row[1]>=len(answered) and now-row[2]<=UNANSWERED_SECONDS]
        return answered+[{'question':text,'answer':'','unanswered':True} for text,_,_ in self.unanswered]
