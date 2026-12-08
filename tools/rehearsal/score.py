"""The board of one run and of a rehearsal: what the owner asked for, counted over the record of ``sim.play``.

  to_cue        seconds from the end of a question to the first cue that answers it (p50, p90 over the questions answered)
  silence       per answer: the seconds the user waited in silence, from the question's end to the first cue plus from each repeat's end to the next cue
  false_cue     cues nobody asked for: a plan that answers no question the friend asked (cloud chatter, a passer-by's question, a cancelled one), or sound after «стоп»
  missed        a friend's question never answered before the next one, when the next one came later than the wait the controller allows (or never)
  false_step    the cursor moved on with no repeat, «дальше» or partial repeat of the user since the portion was said (a stranger's words, nothing, a doubt)
  lost_place    the cursor went back or jumped, or a plan came back by itself (a1's A3 back/jump and A4)
  old_answer    an answer of an older question began after the system had a newer one (a1's A2, not the stop)
Red: ``RED`` (per rehearsal, over all its seeds). An episode: a seed, a moment, the kind, the first cause (the invariant's text and the controller's log before it).
"""
from tools.replay.stand import ANSWER_WAIT_SECONDS, CHATTER_OF_THE_CLOUD, normalize

RED = {'to_cue_p90': 6.0, 'false_cue': 0.05, 'missed': 0.05, 'false_step': 0.02, 'lost_place': 0.01, 'old_answer': 0.02}
WEIGHT = {'old_answer': 6, 'missed': 5, 'lost_place': 5, 'false_step': 4, 'false_cue': 3, 'slow': 1, 'crash': 9}
ADVANCING = ('repeat', 'partial', 'wrong', 'stutter', 'resume', 'self')


def plan_of(c):
    return ' '.join(c[4])


def quantile(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    lo = int(k)
    return round(xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (k - lo), 2)


def cause(out, t, span=4.0):
    """The controller's own lines just before ``t``: the first cause is read there."""
    lines = [m for at, m in getattr(out, 'ctl', []) if t - span <= at <= t + 0.05]
    keep = [m for m in lines if any(w in m for w in ('act=', 'reason=', 'admit', 'question', 'cue', 'stop', 'drop', 'held', 'release'))] or lines
    return ' | '.join(keep[-3:])[:400]


def board(out):
    """The counts of one run and its episodes."""
    said, cues = out.said, [c for c in out.cues if not c[6]]
    friend = [u for u in said if u.kind in ('question', 'fix') and getattr(u, 'who', 'friend') == 'friend']
    cancelled = getattr(out, 'cancelled', set())
    eps, to_cue, silence = [], [], []
    m = {'questions': len(friend), 'cues': len(cues), 'answered': 0, 'missed': 0, 'false_cue': 0, 'false_step': 0, 'lost_place': 0, 'old_answer': 0, 'crash': int(bool(out.crash))}

    def episode(kind, t, text):
        eps.append({'kind': kind, 'seed': out.seed, 'rehearsal': out.profile.get('rehearsal'), 't': t, 'what': text[:300], 'cause': cause(out, t)})

    # to_cue, silence, missed
    for k, u in enumerate(friend):
        nxt = friend[k + 1].onset if k + 1 < len(friend) else float('inf')
        q = u.meaning[1]
        mine = [c for c in cues if u.onset < c[0] < nxt + 0.5 and q.fits(plan_of(c))]
        if u.n in cancelled or any(x.kind == 'stop' and getattr(x, 'who', 'user') != 'other' and u.onset < x.onset < nxt for x in said):
            continue                                       # cancelled («неважно») or stopped by the user: nothing was owed
        if not mine:
            end = min(nxt, max([c[0] for c in out.cues] + [s.offset for s in said] + [0.0]))
            if nxt - u.offset > ANSWER_WAIT_SECONDS + 3.5 and (nxt != float('inf') or end - u.offset > ANSWER_WAIT_SECONDS + 3.5):
                if not any(u.offset < t < u.offset + ANSWER_WAIT_SECONDS + 3.5 for t in out.reconnects):
                    m['missed'] += 1
                    episode('missed', round(u.offset, 2), f'question {u.n} {u.text!r} never answered (next at {nxt if nxt != float("inf") else "end"})')
            continue
        m['answered'] += 1
        wait = max(0.0, mine[0][0] - u.offset)
        to_cue.append(wait)
        if wait > 6.0:
            episode('slow', round(mine[0][0], 2), f'{wait:.1f} s to the first cue of question {u.n} {u.text!r}')
        total = wait
        for r in [x for x in said if x.kind in ADVANCING and mine[0][0] < x.onset < nxt and getattr(x, 'who', 'user') != 'other']:
            after = [c for c in cues if c[0] > r.offset and c[0] < nxt]
            if after:
                total += max(0.0, after[0][0] - r.offset)
        silence.append(total)

    # false cues: a plan that answers nothing the friend asked (or a cancelled question), the cloud's chatter, sound after a stop
    asked = [(u, u.meaning[1]) for u in friend]
    flagged = set()
    for c in cues:
        text = plan_of(c)
        before = [(u, q) for u, q in asked if u.onset < c[0]]
        good = [u for u, q in before if q.fits(text) and u.n not in cancelled]
        chatter = any(normalize(x) and normalize(x) in normalize(text) for x in CHATTER_OF_THE_CLOUD)
        if chatter or not good:
            m['false_cue'] += 1
            flagged.add(c[0])
            episode('false_cue', c[0], f'cue {c[1]!r} of plan {text[:120]!r} answers no question asked' + (' (cloud chatter)' if chatter else ''))
    for inv, t, msg in out.violations:
        if inv == 'A2' and 'стоп' in msg and t not in flagged:
            m['false_cue'] += 1
            episode('false_cue', t, msg)
        elif inv == 'A2':
            m['old_answer'] += 1
            episode('old_answer', t, msg)
        elif inv in ('A3', 'A4') and ('back' in msg or 'jumped' in msg or 'came back' in msg):
            m['lost_place'] += 1
            episode('lost_place', t, msg)
        elif inv == 'A0':
            episode('crash', t, msg)

    # false steps: every advance needs a repeat-like utterance of the user since the portion was said
    last, used = {}, set()
    for t, rev, index, completed, waiting, hearing, call in out.states:
        if rev is None or index is None:
            continue
        before = last.get(rev)
        if before is not None and index == before[1] + 1:
            spoken = [c for c in cues if c[2] == rev and c[3] == before[1] and c[0] <= t]
            since = spoken[0][0] if spoken else before[0]
            own = [u for u in said if since - 0.5 < u.onset <= t and u.n not in used and u.kind in ADVANCING and getattr(u, 'who', 'user') != 'other']
            chunks = next((c[4] for c in cues if c[2] == rev and len(c) > 4 and isinstance(c[4], (tuple, list)) and len(c[4]) > before[1]), None)
            ahead = chunks and normalize(chunks[before[1]]) and [u for u in said if u.onset <= t and u.offset is not None and u.offset >= before[0] - 15
                                                                and u.kind in ADVANCING + ('more',) and normalize(chunks[before[1]]) in normalize(u.text)]
            if own:
                used.add(own[-1].n)
            elif ahead:
                pass                     # g7: the user said this portion ahead of its cue, in the utterance that took the one before it
            else:
                m['false_step'] += 1
                others = [u for u in said if since - 0.5 < u.onset <= t]
                episode('false_step', t, f'revision {rev}: {before[1]} -> {index} with no repeat of the user since {since}; said: '
                                         + '; '.join(f'{u.kind}/{getattr(u, "who", "")} {u.text[:40]!r}' for u in others[-3:]))
        last[rev] = (t, index)
    m['to_cue'], m['silence'] = [round(x, 2) for x in to_cue], [round(x, 2) for x in silence]
    m['invariants'] = sorted({inv for inv, *_ in out.violations})
    return m, eps


def total(rows):
    """The board of a rehearsal: the runs' counts summed, the rates per question (per cue for false cues, per advance-able cue for steps), red or not."""
    agg = {k: sum(r[k] for r in rows) for k in ('questions', 'cues', 'answered', 'missed', 'false_cue', 'false_step', 'lost_place', 'old_answer', 'crash')}
    to_cue = [x for r in rows for x in r['to_cue']]
    silence = [x for r in rows for x in r['silence']]
    q, c = max(1, agg['questions']), max(1, agg['cues'])
    b = {'seeds': len(rows), **agg, 'to_cue_p50': quantile(to_cue, 0.5), 'to_cue_p90': quantile(to_cue, 0.9), 'silence_p50': quantile(silence, 0.5),
         'silence_mean': round(sum(silence) / len(silence), 2) if silence else None,
         'rate': {'false_cue': round(agg['false_cue'] / c, 4), 'missed': round(agg['missed'] / q, 4), 'false_step': round(agg['false_step'] / c, 4),
                  'lost_place': round(agg['lost_place'] / c, 4), 'old_answer': round(agg['old_answer'] / q, 4)}}
    red = [k for k in ('false_cue', 'missed', 'false_step', 'lost_place', 'old_answer') if b['rate'][k] > RED[k]]
    if b['to_cue_p90'] is not None and b['to_cue_p90'] > RED['to_cue_p90']:
        red.insert(0, 'to_cue_p90')
    if agg['crash']:
        red.insert(0, 'crash')
    if agg['questions'] and not agg['answered']:
        red.insert(0, 'nothing_answered')
    # a canary that missed the line mark turns the board red even when everything else is green
    missed = any(getattr(r, 'canary', None) for r in rows) and b['to_cue_p90'] is not None and b['to_cue_p90'] > RED['to_cue_p90']
    b['canary_miss'] = missed
    if missed and 'canary_miss' not in red:
        red.append('canary_miss')
    b['red'] = red
    return b


def worst(episodes, n=20):
    """The worst ``n``: heaviest kind first; first one per (rehearsal, kind), then one per (rehearsal, kind, seed), so the list is not one seed twenty times."""
    ranked = sorted(episodes, key=lambda e: (-WEIGHT.get(e['kind'], 1), e['seed'], e['t'], e['rehearsal'] or ''))
    out, seen = [], set()
    for key in (lambda e: (e['rehearsal'], e['kind']), lambda e: (e['rehearsal'], e['kind'], e['seed'])):
        for e in ranked:
            if len(out) == n:
                return sorted(out, key=lambda e: (-WEIGHT.get(e['kind'], 1), e['rehearsal'] or '', e['seed']))
            if key(e) not in seen and e not in out:
                seen.add(key(e))
                out.append(e)
    return sorted(out, key=lambda e: (-WEIGHT.get(e['kind'], 1), e['rehearsal'] or '', e['seed']))
