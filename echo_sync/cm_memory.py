"""The memory methods of ``ControlledMedia`` (cut from controlled_media.py by tools/split_controlled_media.py). Imports from cm_base, never from controlled_media."""
from .cm_base import (ACK, BACK, ConversationLedger, DICTATION_KEEP_SESSIONS, HISTORY_EXCHANGES, LEDGERS_KEPT, NEXT, Path, REPEAT, RESUME, STOP,
    TURN_MAP_KEEP, _DICTATION_KEPT, _LEDGERS, asked_of, is_followup, logger, progress_note, resolve, unfinished)


class MemoryMixin:
    def _prune_turn_maps(self):
        """c24 P17 (marathon: these grew for the whole call): a map or set keyed by turn keeps the turns the ledger still holds (it is bounded, ``FramelessTurns``) and the
        newest TURN_MAP_KEEP of the others; what was evicted from the ledger can no longer be asked about."""
        live={t['id'] for t in self.ledger.history()}|{self.question_id,self.fast_turn}
        for name in self.TURN_MAPS:
            value=getattr(self,name,None)
            if not isinstance(value,(dict,set)) or len(value)<=TURN_MAP_KEEP:continue
            gone=[key for key in value if key not in live]
            drop=set(gone[:max(0,len(gone)-TURN_MAP_KEEP)]) if isinstance(value,dict) else set(gone)-set(list(gone)[-TURN_MAP_KEEP:])
            if not drop:continue
            if isinstance(value,dict):setattr(self,name,{key:item for key,item in value.items() if key not in drop})
            else:value.difference_update(drop)
    def _active_turn_ids(self):
        """The turns of the question being answered and of the answer being streamed: the ledger must never evict them.

        Every ACK is a turn, so a long dictation pushes the question out of any bounded ledger by arrival order (the
        64-turn ledger lost it after 21-62 ACKs and the prompter went mute: NativeMediaSocket._can_play needs it). Only
        finished history is evicted, which keeps the ledger bounded.
        """
        return {tid for tid in (self.question_id,self.source_segment_id,self.source_id,self.held_source,getattr(self,'fast_turn',None)) if tid}      # c16: and the job's turn, before its first segment says so
    def _convo_open(self,path):
        """U14-S4: the call's ledger (``conversation_ledger`` memory|disk) and its ear on the X-CUE source. Off: nothing is constructed."""
        mode=resolve(self.settings).get('conversation_ledger','off')
        if mode=='off':return
        wall=lambda:self.engine.clock()      # noqa: E731 - M1-a: one clock: ``call_began`` and the ledger's wall stamps are the engine's
        key=(str(path),self.session_id,mode)
        kept=_LEDGERS.get(key) if mode=='memory' else None      # M1-e: a memory ledger lives as long as the process, not the connection: a redial of the session goes on with it
        if kept is not None:kept.use_wall(wall);self.convo=kept;_LEDGERS.move_to_end(key)
        else:self.convo=ConversationLedger(directory=Path(path).parent/'conversation' if mode=='disk' else None,wall=wall,since_on_wall=True)
        if mode=='memory':
            _LEDGERS[key]=self.convo
            while len(_LEDGERS)>LEDGERS_KEPT:_LEDGERS.popitem(last=False)
        self.subscribe_cue(self._ledger_cue)
    def _ledger_turn(self,tid,text=None,revisions=0):
        """U14-S4: a final of the listener's words goes to the ledger with the ``final_rev`` the turn record (``Resolutions``) holds; before the judge has
        looked at it the provider's own count of refinements stands in. The ledger drops an exact (tid, final_rev) repeat."""
        if self.convo is None:return
        try:
            turn=self.ledger.snapshot(tid) if text is None else {'text':text,'revisions':revisions,'final':True,'role':'user'}
            if not turn or not turn.get('final') or turn.get('role')!='user':return
            rec=self.resolutions.records.get(tid)
            rev=max(rec['final_rev'] if rec else 1,1+turn.get('revisions',0))
            self.convo.user_final(tid,turn['text'],final_rev=rev,at=self.clock(),who=BACK if rec and rec.get('resolution')==ACK else None)      # M1-g: the judge heard the prompt said back: our words, not the room's
        except Exception:logger.debug('echo-sync ledger turn failed',exc_info=True)    # noqa: BLE001 - the ledger never costs the call
    def _ledger_answer(self,cue,at):
        """U14-S7: the first cue that begins for a revision writes its answer row; a revision after another supersedes the earlier row. A revision
        none of whose cues began has no row (it was never played, so ``played_words`` never holds it either)."""
        rev=cue.get('revision')
        if rev is None or (self._convo_ans and self._convo_ans[0]==rev):return
        try:
            state=self.state() or {};aid='r%s'%rev
            text=state.get('answer') if state.get('revision')==rev and isinstance(state.get('answer'),str) else None
            self.convo.answer(aid,text or cue.get('text') or '',tid=self.question_id,supersedes=self._convo_ans[1] if self._convo_ans else None,at=at)
            self._convo_ans=(rev,aid)
        except Exception:logger.debug('echo-sync ledger answer failed',exc_info=True)    # noqa: BLE001 - the ledger never costs the call
    def _ledger_cue(self,kind,cue,at,num):
        """U14-S4: the X-CUE source writes what was played (one cue is open at a time, so its ledger id is the current one)."""
        if kind=='began':
            self._ledger_answer(cue,at)      # U14-S7: the answer row stands before the first play of its revision
            self._convo_n+=1;self._convo_cue='c%d'%self._convo_n
            self.convo.play_began(self._convo_cue,cue.get('text') or '',at,num.get('voiced'));return
        name,self._convo_cue=self._convo_cue,None
        if name is None:return
        (self.convo.play_done if kind=='done' else self.convo.play_cut)(name,at)
    def _rule_went_to_the_answer(self,c):
        kind=c.decision.kind
        if kind in (ACK,STOP,REPEAT,NEXT):self.suspended=None      # said to the answer that is current: that is the answer
        if kind in (ACK,REPEAT,NEXT,RESUME):self.fast_mark=None
    def _held_unfinished(self):
        """``{question, spoken_text, unspoken_text}`` of the answer the state holds (being dictated or paused) when something of it is
        left unsaid; else ``None``."""
        state=self.state() or {}
        index,history=state.get('entry'),state.get('history')
        if type(index) is not int or not isinstance(history,list) or not 0<=index<len(history):return None
        entry=history[index]
        return unfinished(entry) if isinstance(entry,dict) and entry.get('status') in ('active','paused') else None
    @staticmethod
    def _superseded(before,after):
        """The answer ``before`` held, when ``after`` shows it interrupted with something unsaid: ``{question, spoken_text, ...}``."""
        index,history=before.get('entry'),after.get('history')
        if type(index) is not int or not isinstance(history,list) or not 0<=index<len(history):return None
        entry=history[index]
        return unfinished(entry) if isinstance(entry,dict) and entry.get('status')=='interrupted' else None
    def _queue_note(self,item):
        """Ruling 5a: an answer was left with something unsaid (a new question, a correction or a return replaced it, or the listener paused
        it). ONE quiet note tells the cloud model what was said of it and what was not (progress_notes.progress_note); it goes up once that
        is safe (``note_actions``). Nothing with ``progress_notes='off'``. A newer note replaces one that has not gone yet."""
        if not item or resolve(self.settings)['progress_notes']!='on':return
        text=progress_note(item)
        if text:self.note_due=text
    def _note_safe(self):
        """May a note go up now? Only when nothing the cloud could say in reply can be dictated, and never while a speakable commit is
        pending (ruling 5c). That is: nobody is speaking and the latest user turn has been taken (a reply would belong to it); no context
        of the current question is waiting for its answer; and either no question is open (after «стоп», a restored answer, a question
        given up), or the open question's answer has been published and its stream is closed (nothing can be added to it any more)."""
        if self.hearing:return False
        user=self.ledger.latest_user()
        if user and (not user['final'] or user['id'] not in self.seen):return False
        if self.context_requested and not self.published:return False
        if self.question_id is None:return True
        if not self.published:return False
        state=self.state()
        return bool(state) and not state.get('streaming')
    def note_actions(self):
        """The note action to send now, if one is due and it is safe (the transport asks on every tick): ``[]`` or ``[{'type': 'note',
        'kind': 'progress', 'epoch', 'text'}]``. Ruling 5c: never more than one note per epoch, and never the same text twice in a row."""
        text=self.note_due
        if text is None or not self._note_safe():return []
        self.note_due=None
        if text==self.noted_text or self.noted_epoch==self.epoch:
            logger.info('echo-sync note skipped kind=progress reason=%s',
                        'same_text' if text==self.noted_text else 'one_per_epoch')
            return []
        self.noted_text=text;self.noted_epoch=self.epoch;self.note_guard=True
        return [{'type':'note','kind':'progress','epoch':self.epoch,'text':text}]
    def _dictation_keep(self):
        """c24-c: what the owner said of dictation and their tempo, for the next call of this session (a reconnect: the plan and the cursor outlive it in SQLite, so does this)."""
        key=getattr(self,'dictation_key',None)
        if key is None:return
        _DICTATION_KEPT[key]=(self.dictation_said,self.dictation_pace.per_word,self.dictation_pace.seen,self.clock())
        while len(_DICTATION_KEPT)>DICTATION_KEEP_SESSIONS:_DICTATION_KEPT.pop(next(iter(_DICTATION_KEPT)))
    def fast_carry(self):
        """U14-S8: the recap of earlier calls for the model's prompt: built once per call, so the prompt stays the same and its cache holds. '' with the flag off or no disk ledger."""
        if self.convo is None or resolve(self.settings).get('ledger_carry')!='on':return ''
        if self._carry is None:
            try:self._carry=self.convo.recap_calls()
            except Exception:logger.debug('echo-sync ledger recap failed',exc_info=True);self._carry=''    # noqa: BLE001 - the ledger never costs the call
        return self._carry
    def fast_recap(self):
        """U14-S10: the topic recap of this call («Ранее в этом разговоре») of what left the window of the last exchanges. '' with the flag off or no ledger."""
        if self.convo is None or resolve(self.settings).get('topic_recap')!='on':return ''
        try:return self.convo.recap(since=self.memory_began,exclude_last_exchanges=HISTORY_EXCHANGES)      # M1-e2: the conversation, a redial included
        except Exception:logger.debug('echo-sync ledger topic recap failed',exc_info=True);return ''    # noqa: BLE001 - the ledger never costs the call
    def _plan_said(self):
        """g28: the whole plan of the answer in play, cued or not (its words are the listener's to say back, never a question)."""
        state=self.state() or {}
        chunks=[chunk for chunk in state.get('chunks') or () if isinstance(chunk,str)]
        return [' '.join(chunks)] if chunks and state.get('question') else []
    def _context_followup(self,text):
        """A bare follow-up over the questions of the state (``followup.is_followup``)."""
        return is_followup(text,asked_of(self.state()))
