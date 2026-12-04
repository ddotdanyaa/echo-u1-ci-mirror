"""The question methods of ``ControlledMedia`` (cut from controlled_media.py by tools/split_controlled_media.py). Imports from cm_base, never from controlled_media."""
from .cm_base import (CORRECTION, Decision, EAR_ASK_HOLD_SECONDS, FAST_TAIL_SECONDS, FAST_TURN, GATE_TALK, HANDED_BACK_WAIT_SECONDS, NEXT,
    NUMBER_DOUBT, NUMBER_PREMISE, NUMBER_TRUSTS, PLAN_BACK_SECONDS, QUESTION, QUIET, RESUME, RETOLD_WORDS, SOURCES_DIFFER, STOP, SequenceMatcher,
    TEMPO_FILLER_SECONDS, UNANSWERED_KEPT, UNANSWERED_MIN_WORDS, UNANSWERED_SECONDS, _ENDS_SENTENCE, _content, _stems, analyze, command_ruling,
    gate_decide, logger, needs_current_data, needs_verification, norm_words, probe, quick_answer, quick_stated, same_question, strip_fillers,
    wide_refusal)


class QuestionMixin:
    def _nothing_confirmed(self):
        """Has the listener confirmed nothing of the answer of the current question: its first portion still waits?"""
        state=self.state()
        return bool(state and self.revision is not None and state.get('revision')==self.revision and not state.get('completed')
                    and state.get('chunk_index')==0 and not state.get('stream_waiting_next'))
    def _aside(self,user):
        """Was the latest user turn only an aside - something the listener said between the question and the first event of its
        answer («повтори», «ну», a cough, another voice), taken by the controller and NOT taken for a question? Then the question is
        where it was and the answer that begins now is the answer to it (DEF-STATE-05: it used to be dropped, for good). Not while that
        turn is still being spoken (whose it is cannot be told), not after «стоп» (no question), and not once the answer has begun
        (something of it is published: a filler that published nothing has not begun it, w3_07 on candidate 12): then a turn after the listener's
        repeat is the model's chatter (``_continues_cut_answer`` decides)."""
        return bool(user and self.question_id and user['id']!=self.question_id and user['final'] and user['id'] in self.seen
                    and not self.published)
    def _act_verdict(self,reason,basis):
        """What the gate says of this entry; read-only. 'stale': the evidence was about another reply token or another plan revision than stands now (an element of ``basis`` that is not
        stated is not compared; no basis: the evidence is this very event). 'park': the row needs a confirmed witness and has none (step 3: nothing is parked yet). Else 'do'."""
        if basis is not None:
            token,revision=basis[0],basis[1]
            if token is not None and token!=self.epoch:return 'stale'
            if revision is not None and revision!=(self.state() or {}).get('revision'):return 'stale'
        return 'do'
    def _order_cue(self,kind,cue,at,num):
        """U20-S5: an answer cue that began is played; the OrderLedger keys it by the epoch the cue was made in."""
        if kind=='began' and self.order_guard!='off' and isinstance(cue.get('epoch'),int):self.order.play(cue['epoch'])
        if kind=='began' and isinstance(cue.get('epoch'),int):self.resolutions.answered(cue['epoch'])    # X-TURN: that question is answered
    def _rescue_first_cue(self,qid):
        """F1 round 2: a meaning first cue of an open sentence waits for its clause end or a word past the first-cue window. A producer
        that falls silent before either, its turn still open, would leave the text that did arrive unspoken and the question given up.
        Before the watchdog gives up, the first cue is chosen from what arrived, as when the producer's turn is over (``stalled``); the
        answer itself goes on (a first segment's silence proves nothing about its end, Task 2)."""
        if self.published:return []
        mine=[tid for tid,owner in self.owners.items() if owner==qid and tid not in self.retired_assistants]
        for tid in sorted(mine,key=lambda tid:self.activity_at.get(tid,0.0),reverse=True):
            turn=self.ledger.snapshot(tid)
            if turn and turn['valid'] and turn['role']=='assistant' and not turn['final'] and str(turn['text'] or '').strip():
                logger.info('echo-sync decision kind=answer reason=first_cue_on_stall turn=%s',tid)
                return self._source(turn,stalled=True)
        return []
    def _last_sign_of_life(self,qid):
        """When the cloud last did anything for this question: an event (created, grown, finished) of an assistant turn it owns; else
        ``None``. Only the last 64 turns are remembered, which is all a question can have."""
        times=[self.activity_at.get(tid) for tid,owner in self.owners.items() if owner==qid and tid in self.activity_at]
        times+=[self.turn_done_at.get(tid) for tid,owner in self.owners.items() if owner==qid and tid in self.turn_done_at]
        return max(times,default=None)
    def _watchdog_window(self,qid):
        """U20-S6 (pure extraction from ``_answer_watchdog``): where the silence of the cloud is counted from and how long it may last for this question: ``(start, wait)``."""
        start=max(self.question_clock if self.question_clock is not None else 0.0,self.user_done_at.get(qid,0.0))
        wait=self.answer_wait_seconds
        if (not self.direct_content or self.lookup_served) and not self.refused_lookup:
            if self.delivery_ready and self.delivered_at is not None:
                # c8: after a no-source result the model has nothing to read: the plain wait (the sourced budget is for reading sources)
                start=max(start,self.delivered_at,self.context_appended_at or 0.0);wait=wait if self.source_missing else (self.lookup_answer_wait_seconds or wait)
            else:start+=self.lookup_wait_seconds
        if self.fast_handed==qid and self.fast_handed_at is not None and self.direct_content and HANDED_BACK_WAIT_SECONDS<wait and str(self.question_text or '').rstrip().endswith('?'):      # c24 P18 (half_hour seed 11): both jobs failed and the question is the cloud's: its silence from the hand back on is bounded by a wait of its own; only for a question asked as one («?»): talk keeps the long wait and says nothing (w8 E85)
            start=max(start,self.fast_handed_at);wait=HANDED_BACK_WAIT_SECONDS
        return start,wait
    def _delegation(self,event):
        item=event.get('item')
        if self.source_delivery!='delegation' or not isinstance(item,dict) or item.get('target')!='client':return []
        did,uid=item.get('id'),item.get('user_bidi_turn_id')
        if not all(isinstance(x,str) and 0<len(x)<=200 for x in (did,uid)):return []
        if uid!=self.question_id:
            self.early_delegations[uid]=did
            while len(self.early_delegations)>4:self.early_delegations.pop(next(iter(self.early_delegations)))
            if self.candidate and self.candidate['id']==uid:return [] if 'job' in self.candidate else self._admit('delegation')     # H2: kept for the verdict
            if uid in (self.fast_passed,self.fast_declined):return self._fast_no_search(uid)
            user=self.ledger.snapshot(uid)
            if user and user['valid'] and user['role']=='user' and uid not in self.seen:
                decision=analyze(user['text'],self._heard_with(self.state()),[],self.settings)
                enough=len(user['text'].split())>=3 or bool((self.state() or {}).get('history'))
                if enough and decision.kind in (QUESTION,CORRECTION):
                    return self._accept_user(user,boundary='provider_delegation',cause='delegation')
            return []
        if self.delegation_id:return []
        self.delegation_id=did
        if self.direct_content:return self._delegated_lookup()
        return self._context_action()
    def _part(self):
        """H7 item 0: what every judgement of the open question by words reads: with the text channel on the part of it that asks (``classifier.question_part``), not the remark around it; with it off the question as it was."""
        return self.question_part or self.question_text
    def _resolve(self,c):
        """X-TURN: the one record of this utterance (``Resolutions``): what the judge made of it and why. It records and logs; the first decision stands."""
        if c.decision is None:return
        kind=getattr(c.decision,'kind',None)
        onset=self.user_started_at.get(c.tid,self.user_done_at.get(c.tid))      # when the user began to speak, else when they finished
        rec,outcome=self.resolutions.resolve(c.tid,resolution=kind,cause=c.cause,epoch=self.epoch,onset=onset,rule=c.rule,reason=getattr(c.decision,'reason',None),
                                             revision=(c.state or {}).get('revision'),going=c.going)
        logger.info(self.resolutions.line(rec,outcome));self._ledger_turn(c.tid)
    def _void_before(self,tid):
        """X-TURN: a question that opens epoch ``self.epoch`` voids the questions of older epochs that nobody answered."""
        voided=self.resolutions.void_before(tid,self.epoch)
        if voided:logger.info('echo-sync resolution void tid=%s epoch=%s void=%s',tid,self.epoch,','.join(map(str,voided)))
    def _rule_bank_question(self,c):
        if (c.decision.kind==QUIET or c.decision.reason=='attempt_ru_alignment') and not (c.tail or c.utterance) and not self._said_back(c.text) and self._bank_asks(c.text,c.state):
            c.decision=Decision(QUESTION,'bank_question',probe('strip_fillers',c.text,settings=self.settings) or c.text,None);c.spoke('bank_question')      # g1-ladder
    def _rule_asked_again_unheard(self,c):
        if c.decision.kind==QUESTION and not (c.tail or c.utterance) and self._asked_again_unheard(c.turn,c.text,c.state):
            logger.info('echo-sync decision kind=silent reason=asked_again_before_its_answer revision=%s',(c.state or {}).get('revision'))
            c.decision=Decision(QUIET,'asked_again_before_its_answer',None,None);c.spoke('asked_again_unheard')
    def _rule_joined_question(self,c):
        if (c.decision.kind==QUIET or c.decision.reason=='topic_while_waiting') and not c.tail and not c.utterance:
            # W1F-B (C2, sc01): the pieces of a question cut into short finals, each nothing alone, are judged joined. c7-meta round 2: a
            # topic phrase that would name a new question while a portion waits is first tried as the tail of such a cut question.
            found=self._joined_question(c.tid,c.text,c.state)
            if found:
                c.text,c.decision,c.pieces=found;c.spoke('joined_question')
                logger.info('echo-sync decision kind=%s reason=joined_question pieces=%s revision=%s',c.decision.kind,len(c.pieces)+1,
                            (c.state or {}).get('revision'))
    def _rule_request_goes_on(self,c):
        if c.decision.kind in (QUESTION,RESUME,NEXT) and not c.tail and not c.utterance:
            # W1F-B (TR-FRAG, w1_08 step 4): a fragment of a request just served locally goes on with that request.
            request=self._request_goes_on(c.tid,c.text,c.state)
            if request:
                c.text,c.decision=request;c.turn={**c.turn,'text':c.text};c.spoke('request_goes_on')
                logger.info('echo-sync decision kind=%s reason=request_goes_on revision=%s',c.decision.kind,(c.state or {}).get('revision'))
    def _number_witness(self,local,text,tid):
        """Fable 10.11 (20:54, U36: the ear heard 122, the cloud 322, the base said the article 322 as if sure; the owner had said 422). The base's answer hangs on the number, and the two witnesses of this
        utterance name different ones. Once (``NUMBER_TRUSTS``) that is the ear mishearing, a sixth of the numbered finals of the calls: the cloud's answer goes, as ever. They differ AGAIN within
        ``UNANSWERED_SECONDS``, on these numbers or others (the speaker said the number again: the first answer was not his): the doubt is not settled by one witness: one exact question (the two numbers
        and «say it again»: neither may be right), and past it the answer says which number it stands on (``NUMBER_PREMISE``). The same number from both ends the doubt. One witness: ``local``."""
        if not local or local==SOURCES_DIFFER:return local
        heard=self._ear_safely(self._ear_words,text,self._ear_floor(tid),self._split_after(tid),default='')
        numbers=lambda said:frozenset(atom[1:] for atom in self._protected_atoms(said)[0] if atom.startswith('#'))
        cloud,ear=numbers(text),numbers(heard or '')
        if not (cloud-ear and ear-cloud):
            if cloud and ear:self.number_asked=None      # both witnesses, one number: the doubt is over
            return local
        now=self.clock();asked=self.number_asked[0] if self.number_asked and now-self.number_asked[1]<=UNANSWERED_SECONDS else 0
        self.number_asked=(asked+1,now)
        if local==quick_answer(text):local=quick_stated(text) or local      # U43 (a): a figure over two witnesses names its operands: a wrong one is heard
        lang='en' if sum(char.isascii() and char.isalpha() for char in text)*2>sum(char.isalpha() for char in text) else 'ru'
        logger.info('echo-sync decision kind=%s reason=two_witnesses_two_numbers differed=%s revision=%s','trust' if asked<NUMBER_TRUSTS else 'clarify' if asked==NUMBER_TRUSTS else 'premise',asked,(self.state() or {}).get('revision'))
        if asked<NUMBER_TRUSTS:return local
        if asked>NUMBER_TRUSTS:return NUMBER_PREMISE[lang].format(*sorted(cloud-ear)[:1],local)
        return NUMBER_DOUBT[lang].format(*sorted(ear-cloud)[:1],*sorted(cloud-ear)[:1])
    def _reference_due(self,now):
        """g14: the base's answer held for the rest of a number (``reference_wait``) goes once SPLIT_JOIN_SECONDS have passed with no continuation; a new question has taken its place otherwise."""
        wait=self.reference_wait
        if wait is None or now<wait[2]:return []
        self.reference_wait=None
        if wait[0]!=self.question_id or self.published or self.local_answer:return []
        cue=self._publish_reference(wait[1])
        return [{'type':'route','route':'local_reference'}]+cue+self._release_result() if cue is not None else []
    def _reference_at_final(self,tid):
        """A question taken on a partial (the model's delegation came first): the base had to wait for the final of the question."""
        if self.user_boundaries.get(tid)!='provider_delegation' or self.local_answer or self.published:return []
        said=self.ledger.snapshot(tid)['text']
        hit=self._reference(said) or self._reference_tail(said)
        return (self._publish_reference(hit) or []) if hit else []
    def _gate_talk(self,text):
        """w8-admission: the profile's ``gate_text`` is on and the text gate (gate_text.py) says «talk»: silence without a job. «question» and «unknown» change nothing.
        What it weighs: the answer in play (its question, the answer), then the quiet finals since, oldest first; two finals after the answer put it out of play."""
        if (self.settings or {}).get('gate_text')!='on':return False
        pieces=[{'text':piece[1],'kind':'speech'} for piece in self.quiet_pieces if piece[1]!=text][-2:]
        played=self.fast_in_play() if self.fast_on else None
        verdict=gate_decide(text,([{'text':played[0],'kind':'speech'},{'text':played[1],'kind':'answer'}] if played and played[1] else [])+pieces)
        if verdict.kind==GATE_TALK:logger.info('echo-sync gate_text kind=talk reason=%s',verdict.reason)
        return verdict.kind==GATE_TALK
    def _take_back(self,turn,state,boundary,resume=False):
        """Rule 5: the plan an admission took over comes back at once when the listener's next words are said to it, and the intruder is dropped. Its history
        entry (``suspended``) still holds it: the engine restores it from the first unconfirmed portion, and the final is judged on it. ``resume``: «продолжай»
        while nobody has taken the new answer up. The final that confirms the answer that is current keeps it. None: the plan does not come back."""
        if self._suspended_entry(state) is None:
            self.suspended=None;return None
        if resume:
            if state.get('chunk_index'):return None
        elif (self.fast_call and self.suspended.get('paused')) or not self._said_to_the_plan(turn['text'],state):return None     # H6 item 2 (R4): a stopped plan stays stopped: a try is no resume, the engine says so too
        index=self.suspended['entry'];self.suspended=None
        reply=self.engine.resume_entry(self.session_id,index,explicit=resume)
        if reply is None:return None
        cut=self._drop_question()
        if not resume:self.note_due=None        # the note that the plan was left: it was not (a return said in words hands on what it always handed on)
        logger.info('echo-sync decision kind=resume reason=suspended_plan_taken_back revision=%s',(self.state() or {}).get('revision'))
        if resume:self.first_since=None;self.first_hold_from=None;return cut+self._cue_unless_spoken_over(reply,first=True)      # c24-a1 (P13, fuzz seed 1): said again from its first unconfirmed portion, it waits for the speech going on as a first cue does; c24-a2 (P07): with the owner already speaking it waits for the silence
        self.seen.discard(turn['id'])
        return cut+self._accept_user(turn,boundary=boundary,cause='resume')
    def _suspended_entry(self,state):
        """The history entry of the suspended plan while it can still be taken up (something unsaid, its portions kept), else None."""
        index=self.suspended['entry'] if self.suspended else None
        history=(state or {}).get('history') or []
        entry=history[index] if type(index) is int and 0<=index<len(history) else None
        if not isinstance(entry,dict) or entry.get('status')!='interrupted' or not isinstance(entry.get('chunks'),list):return None
        spoken=entry.get('spoken')
        return entry if type(spoken) is int and 0<=spoken<len(entry['chunks']) else None
    def _declined(self,qid):
        """Did the cloud answer this question with no more than a backchannel («Угу», «Хорошо, рад помочь!») or the older answer told again? Then it took the
    turn for nothing to answer. H2: the verdict is the job's; the cloud's word counts only for a question handed back to it (or with no channel).
    A question joined from pieces the cloud already answered whole (``_adopt_reply``: ``piece_answered``) is owed nothing either."""
        if qid and self.fast_declined==qid:return True
        if qid and getattr(self,'piece_answered',None)==qid:return True
        if self.fast_on and self.fast_handed!=qid:return False
        return self.plan_told==qid or any(self.owners.get(t['id'])==qid and t['role']=='assistant' and t['final'] and self._backchannel(t['text'])
                                          for t in self.ledger.history())
    def _retells_the_plan(self,turn):
        """Rule 4: the reply to a question is the plan that question took over, or the answer before it, told again: its words are that answer's, in that order,
        and it says nothing of the question's that the answer does not (an answer that explains the same thing in other words is an answer). ``None`` while its
        first sentence is not over and it may still be."""
        if self.published:return False
        state=self.state() or {}
        entry=self._suspended_entry(state) or next((e for e in reversed(state.get('history') or ()) if isinstance(e,dict) and e.get('answer')),None)
        if entry is None:return False
        text=turn['text'];said=[item[0] for item in _content(text)];own=[item[0] for item in _content(str(entry.get('answer') or ''))]
        asked=_stems(self.question_tail or self.question_text)
        if len(said)<2 or len(own)<2 or (asked&set(said))-set(own) or asked&_stems(str(entry.get('question') or '')):return False   # the same subject may be told again
        told=sum(block.size for block in SequenceMatcher(None,own,said,autojunk=False).get_matching_blocks() if block.size>=2)
        if not (turn['final'] or _ENDS_SENTENCE.search(text)):return None if told==len(said) else False
        return told>=min(RETOLD_WORDS,len(own)) and told*10>=len(said)*7
    def _plan_after_decline(self,now):
        """The cloud answered the question that took a plan over with a backchannel and nothing followed in the grace window: the plan goes on. A question on
        the lookup route stays: its sources may still bring the answer (the watchdog then). H2: the job's verdict is whole at once, on any route: the question is dropped, the
        plan that gave way to it goes on, and a final that waited for the job stays."""
        qid=self.question_id
        if qid and self._newer_asked(now):return []      # c24 P16 (ladder L4 seed 1 @105.24): the ear has heard a newer question whose final is still to come: the old plan does not cut in as its answer
        if qid and qid==self.fast_declined:
            if self.hearing or self.ear_first is not None or (self.tempo_live and (self.tempo_awaits is not None or self._tempo_unheard(now) or (self.candidate and 'job' in self.candidate) or (self.tempo_ended is not None and now<self.tempo_ended+TEMPO_FILLER_SECONDS))):return []      # the speech that has just ended may be what comes next (241.45-241.7 of the call); H5 item 1: it is a replay too
            waiting=self.candidate
            cut=self._drop_question();self.candidate=waiting
            return self._resume_after_nothing(cut) or []
        if not qid or self.published or not (self.suspended or {}).get('gives_back') or not self.direct_content or self.hearing or not self._declined(qid):return []
        if self.fast_handed==qid:return []      # w10 R10.2 (rehearsal Р051): the job FAILED and the cloud has only a backchannel: no verdict of talk; the watchdog says so, the older plan stays in the history
        last=self._last_sign_of_life(qid)
        if last is None or now-last<self.answer_grace_seconds:return []
        return self._resume_after_nothing(self._drop_question()) or []
    def _admitted_after_newer(self):
        """c25-a G1 admitted_answer (Р027 seed 105, Р078 seed 100): the answer of the question in play is about to sound first, and the ear has heard another question
        begin after that question's speech ended: it would be the older question's answer after the newer one."""
        heard=self.ear_asked_input;turn=self.ledger.snapshot(self.question_id) if self.question_id else None
        if not heard or not turn or type(turn.get('end_ms')) not in (int,float):return False
        if heard[0]<=turn['end_ms']:return False
        latest=self.ledger.latest_user()      # h4: the ear's piece of the question's own breath may start after a turn the cloud cut: a newer turn of the cloud must be there too
        if not latest or latest.get('id')==self.question_id or type(latest.get('start_ms')) not in (int,float) or latest['start_ms']<turn['end_ms']:return False
        try:return not same_question(heard[1],turn.get('text') or '')
        except Exception:return False      # noqa: BLE001 - not sure: as before
    def _same_as_asked(self,text):
        """c25-a: the question in play read again (c24-c ``_read_again``: the portion again) is no newer question."""
        try:return bool(self.question_text) and same_question(text,self.question_text)
        except Exception:return True      # noqa: BLE001 - not sure: no newer question
    def _newer_asked(self,now):
        """c24 P16: has the ear heard a question after the question in play was asked, within EAR_ASK_HOLD_SECONDS? Its final decides what comes next."""
        return self.ear_asked is not None and self.question_clock is not None and self.ear_asked>self.question_clock and now-self.ear_asked<EAR_ASK_HOLD_SECONDS
    def _resume_after_nothing(self,cut):
        """Nobody answered the question that took the plan over: the plan goes on. Actions, or None when there is no plan to go back to. ``cut``: what the drop of that question told the transport (``_drop_question``)."""
        state=self.state() or {}
        entry=self._suspended_entry(state)
        if entry is None or not self.suspended.get('gives_back') or not self._plan_stands(state):return None
        if self._stale_return(state):return None
        if self.suspended.get('asked_before'):      # c25-a G1 plan_goes_on_after_no_answer (Р086 seed 101 @112.9): a question heard after this plan's cue, before the one that took it over, is still unanswered: the plan going on would be an old answer to it
            logger.info('echo-sync decision kind=silent reason=plan_stays_after_a_newer_question revision=%s',state.get('revision'));return None
        index=self.suspended['entry'];stopped=self.suspended.get('paused');self.suspended=None
        reply=self.engine.resume_entry(self.session_id,index)
        if reply is None:return None
        self.note_due=None
        if stopped:                 # H5 item 3: it comes back as it was: nothing is said until the listener resumes
            self._reply('стоп',f'{self.nonce}:stopped:{self.epoch}',decided=command_ruling(STOP))
            return []
        logger.info('echo-sync decision kind=resume reason=plan_goes_on_after_no_answer revision=%s',(self.state() or {}).get('revision'))
        return cut+self._cue(reply)
    def _stale_return(self,state):
        """U15-S10 (``stale_return_guard``): the plan was interrupted in epoch E and a question of a later epoch opened after (the turn record, ``Resolutions``): by itself it does not come back, only an explicit «продолжай»
        does. Shadow: told and counted. True: the return is blocked."""
        mode=self.stale_return_guard;was=(self.suspended or {}).get('epoch')
        if mode=='off' or was is None:return False
        newer=[rec['tid'] for rec in self.resolutions.records.values() if rec['resolution']=='question' and isinstance(rec['epoch'],int) and rec['epoch']>was]
        if not newer:return False
        self.stale_would+=1
        logger.info('echo-sync stale_return_guard mode=%s plan_epoch=%s newer=%s would=block count=%s revision=%s',mode,was,newer[-1],self.stale_would,state.get('revision'))
        return mode=='on'
    def _plan_stands(self,state):
        """H6 item 2, the one rule (N4, R3): may the plan a question took over go on by itself? No newer answer was given since, it was cued less than PLAN_BACK_SECONDS ago, the listener was at it. With the channel off G3 stands as it was."""
        plan=self.suspended
        if not self.fast_call:return plan.get('age') is None or plan['age']<PLAN_BACK_SECONDS       # R08-1: the age limit of H6 item 2 holds with the channel off too
        newer=any(isinstance(entry,dict) and entry.get('answer') for entry in (state.get('history') or [])[plan['entry']+1:])
        fresh=plan.get('cued') is None or self.clock()-plan['cued']<PLAN_BACK_SECONDS
        if not newer and fresh and plan.get('at_it'):return True
        logger.info('echo-sync decision kind=silent reason=plan_stays_in_the_history newer=%s fresh=%s at_it=%s revision=%s',newer,fresh,plan.get('at_it'),state.get('revision'))
        return False
    # ---- H6 item 10: the prepared speech (``prepared_speech`` = "on"; see SPEECH_STARTS) -----------------------------------------------------------------------------
    def prepare_speech(self,text):
        """The host: the material of this call is the speech it prompts."""
        text=' '.join(str(text or '').split())
        self.speech={'text':text,'entry':None} if text else None
    def _speech_resumes(self):
        """The answer to a question asked in the middle of the speech is over: the speech goes on where it stopped. It is the plan of this call: no rule of a plan given back holds it (``_plan_stands``)."""
        speech=self.speech;state=self.state() or {}
        if not speech or speech['entry'] is None or not state.get('completed') or state.get('entry')==speech['entry']:return []
        reply=self.engine.resume_entry(self.session_id,speech['entry'])
        if reply is None:return []
        cut=self._drop_question();self.suspended=None;self.note_due=None
        speech['entry']=(self.state() or {}).get('entry')
        logger.info('echo-sync decision kind=resume reason=prepared_speech_goes_on revision=%s',(self.state() or {}).get('revision'))
        return cut+self._cue(reply)
    @staticmethod
    def _cloud_tail(asked,said):
        """c25-b case 1: ``said`` of the cloud from where the ear's tail question begins (its first two words, the last place they stand), else ``said`` as it is."""
        head=norm_words(asked)[:2];words=str(said).split()
        for at in range(len(words)-len(head),-1,-1):
            if norm_words(' '.join(words[at:at+len(head)]))==head:return ' '.join(words[at:])
        return said
    def _lookup_routed(self,asked):
        """c22-speed (``ear_lookup``): would the route take this question to the public search: the search is required, the question may reach it (``public_search_allowed``: no word of the listener's own affairs),
        and it needs a source."""
        history=(self.state() or {}).get('history',())
        return self.lookup_policy=='required' and self.public_search_allowed(asked) and not quick_answer(asked) and (needs_verification(asked,history) or (self.fast_call and needs_current_data(asked,history)))
    def _ear_reads(self,first,said):
        """c16: does ``said`` of the cloud read as what the ear opened: the rule that adopts a job (``wide_refusal``: the parts that ask, every number, «не» and role, a preface around them no conflict)?"""
        if first.get('tail'):said=self._cloud_tail(first['asked'],said)      # c25-b case 1: the preface of the breath is not the question's («одну книжку» is no number of it)
        rule=wide_refusal(first['asked'] or first['text'],said,strip=lambda text:strip_fillers(text,self.settings),whole=True)
        if rule and first.get('rule')!=rule:
            first['rule']=rule
            logger.info('echo-sync ear first=unread rule=%s uid=%s',rule,first['run'][-1]['uid'])
        return rule is None
    def fast_questions(self):
        """The finals a job may run for: what a cancel leaves alone."""
        return [self.question_id]+([self.candidate['id']] if self.candidate else [])
    def _keep_unanswered(self,text):
        """ROOT-2: a declined utterance of substance stays the next job's context until an answer is given or ``UNANSWERED_SECONDS`` pass (``fast_exchanges``)."""
        text=' '.join(str(text or '').split())
        if len(norm_words(text))<UNANSWERED_MIN_WORDS or any(row[0]==text for row in self.unanswered):return
        answered=len([row for row in self.fast_exchanges() if not row.get('unanswered')])       # the same count ``fast_exchanges`` drops the row by
        self.unanswered=(self.unanswered+[(text,answered,self.engine.clock())])[-UNANSWERED_KEPT:]
    def _fast_release(self,route,**extra):
        """The open question (``route``: 'model' - the model-knowledge route; 'sources' - the lookup gave them, ``extra['sources']``; 'unsourced' - the lookup gave none and the
        question is a stable reference) asks the channel for its text: ONE ``fast`` action per question. The channel adopts the job the ear prepared when it is this question's,
        else starts one. The route 'model' gets none for a question the cloud answers because its job failed. A question taken on a partial
        (the model's delegation) waits for its final (rule 2): half a question is not judged. The channel has one job: a candidate's goes, and it is asked again after this one."""
        if not self.fast_on or self.fast_asked is not None or not self.question_id or self.local_answer:return []
        if self.user_boundaries.get(self.question_id)=='provider_delegation' and not self._question_final():return []
        if route=='model' and self.fast_handed==self.question_id:return []
        if self.candidate and self.candidate.get('job'):
            for key in ('over','verdict'):self.candidate.pop(key,None)
            self.candidate.update(job=None,said='')
        asked=self.fast_text or self.question_text
        if self._fast_tail_waits(asked,route,extra):return []
        self.fast_n+=1;turn=f'{FAST_TURN}{self.fast_n}';self.fast_asked=(self.question_id,turn);self.fast_route=(route,extra)
        return [{'type':'fast','op':'release','epoch':self.epoch,'qid':self.question_id,'turn':turn,'question':asked,'route':route,**self._fast_also(asked,self.question_id),**extra}]
    def _fast_also(self,asked,tid=None):
        """H6 item 3: the ear's words of ``asked`` for the job, when they differ from the cloud's."""
        heard=self._ear_safely(self._ear_words,asked,self._ear_floor(tid) if tid else None,self._split_after(tid),default='')
        return {'also':heard} if heard else {}
    def _split_after(self,tid):
        """c23 (c22-break P04, fuzz seed 6): has the cloud opened a user turn after ``tid``? Then it heard the speech after it as another utterance: the ear's next breath is that one's, not a hole of this final."""
        if not tid:return False
        users=[turn['id'] for turn in self.ledger.history() if turn['role']=='user']
        return tid in users and users.index(tid)<len(users)-1
    def _fast_ask(self):
        """Rule 2: the final with no form goes to the job once what that final does is done. A job at a time: an answer is not cut for it, it waits for the job of the question."""
        candidate=self.candidate
        if not self.fast_on or not candidate or 'job' not in candidate or candidate['job'] or self._fast_running():return []
        asked=candidate.get('ask') or candidate['text']
        if self._said_back(asked):
            self.candidate=None;self.fast_passed=candidate['id']
            logger.info('echo-sync decision kind=silent reason=said_back revision=%s',(self.state() or {}).get('revision'))
            self._tempo_declined()
            return self._fast_no_search(candidate['id'])
        if self._tail_open(asked) and self.clock()<candidate.setdefault('until',self.clock()+FAST_TAIL_SECONDS):return []     # H6 item 3, ``tick``
        self.fast_n+=1;candidate['job']=f'{FAST_TURN}{self.fast_n}'
        return [{'type':'fast','op':'release','epoch':self.epoch,'qid':candidate['id'],'turn':candidate['job'],'question':asked,'route':'candidate',**self._fast_also(asked,candidate['id'])}]
    def _fallback_refused(self,tid,why):
        """H5 item 7, H6 item 1: the cloud's text as a fallback is refused: ``why`` 'number': it has a number the question does not have (``says_a_number``: the wrong year of the fuzz, one failure away), 'short': no whole answer, 'talk':
        nothing but talk about itself. An honest failure beats a wrong word. What was said stands and the answer ends there; with nothing said the question is given up and the failure is said, as the watchdog says it: «Не нашёл» where
        the lookup found nothing. The plan stays where the listener's words can take it back."""
        self.retired_assistants.add(tid)
        logger.info('echo-sync decision kind=silent reason=fallback_%s_refused revision=%s',why,(self.state() or {}).get('revision'))
        if self.published:return self._fast_closed()
        epoch=self.epoch;missing=self.source_missing
        self._drop_question()
        return [{'type':'unanswered','epoch':epoch,'reason':f'fallback_{why}_refused',**({'code':'controlled_sources_unavailable'} if missing else {})}]
    def _fast_told(self,uid):
        """The open question ``uid`` turned out to be none: the model's delegation on it goes the way of a final's (``_fast_no_search``), or it waits for a result that never comes (DEF-T-B15)."""
        if self.delegation_id:self.early_delegations[uid]=self.delegation_id
