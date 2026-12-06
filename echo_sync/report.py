def per_journal_report(per_journal_verdicts, present_after):
    """ROW-U25.1.4: one row per journal with an acceptance label.

    правильно — no blocking deltas and distinct_questions_stable is True.
    неверно — any stale/failures/stuck/back growth (blocking deltas present).
    пропуск — journal missing from present_after.
    таймаут — timeouts_delta > 0 (and no blocking deltas).
    """
    rows = []
    for journal_id, verdict in per_journal_verdicts.items():
        blocking = verdict.get("blocking_deltas") or []
        stable = verdict.get("distinct_questions_stable", True)
        timeouts_delta = verdict.get("timeouts_delta", 0)
        if blocking:
            acceptance = "неверно"
        elif timeouts_delta > 0:
            acceptance = "таймаут"
        elif stable:
            acceptance = "правильно"
        else:
            acceptance = "неверно"
        rows.append({"journal_id": journal_id, "acceptance": acceptance})
    known = set(per_journal_verdicts) | set(present_after)
    for journal_id in present_after:
        if journal_id not in per_journal_verdicts:
            rows.append({"journal_id": journal_id, "acceptance": "пропуск"})
    if "journal_missing" not in known:
        rows.append({"journal_id": "journal_missing", "acceptance": "пропуск"})
    return rows
