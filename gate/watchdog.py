#!/usr/bin/env python
"""Сторож станка: чистая функция решения (контракт 05.12 01:12, решение 3).

Вход: JSON запусков (`gh run list --json ...`), либо список, либо {"now","andon","runs":[...]}.
Поля запуска: databaseId, workflowName, status, conclusion, createdAt, startedAt,
updatedAt, attempt (run_attempt), inputs (для dispatch), log (хвост журнала упавшего).
Цель/входы — из displayTitle (`train target=<t> ids=<ids> retry=<r>`), группы и медианы по цели.
Подпись: `::error::sig=<подпись>` в журнале (главнее) или шаблоны INFRA. Действия: cancel, dispatch, rerun_failed, andon_on, rollback.
Выход: одна строка JSON {"actions":[{do,run_id,workflow,inputs,sig,why}],"median_s":N|null}.
Код 0; внутренний сбой — 3. Сам ничего не меняет: команды gh выполняет guard.yml.
"""
import json, re, statistics, sys
from datetime import datetime, timezone

FACTOR = 3        # порог зависания: 3x медианы (Ф5)
MIN_SAMPLES = 3   # меньше полных прогонов -> медианы нет, действует только timeout-minutes
WINDOW = 20       # последних полных прогонов на медиану

# Подписи сбоя инфраструктуры. Регулярок Bernstein локально нет (клон не скачан,
# в A4_bernstein_latest.md их текста нет) -> свои по списку из задания.
INFRA = [
    ("exit137", re.compile(r"exit(?:ed with)? code 137\b|\bOOMKilled\b|Killed\s+python", re.I)),
    ("runner_lost", re.compile(r"runner has received a shutdown signal|lost communication with the server|"
                               r"runner.{0,40}\blost\b|hosted runner.{0,60}(?:lost|unavailable)", re.I)),
    ("canceled", re.compile(r"The operation was canceled", re.I)),
    ("network", re.compile(r"ECONNRESET|ETIMEDOUT|ECONNREFUSED|Connection (?:reset|timed out)|"
                           r"Could not resolve host|TLS handshake timeout|Temporary failure in name resolution|"
                           r"\b50[234] (?:Bad Gateway|Service Unavailable|Gateway Time-?out)|"
                           r"RPC failed|early EOF|unable to access 'https", re.I)),
]


SIG_RX = re.compile(r"::error::\s*sig=([\w:./\-]+)")
# сбои станка (Андон при повторе): подпись из sig= по этим классам; отказ правки сюда не входит
STATION_RX = re.compile(r"^(?:infra:|no_red_base$|no_requirements$|no_tests$|gitleaks|gate_infra)")
LEGACY = {n for n, _ in INFRA}
FAILED = ("failure", "timed_out", "startup_failure")
ROLLBACK_WF = ("train", "s0")


def classify(text):
    """Подпись сбоя по журналу: `::error::sig=<подпись>` главнее, потом свои шаблоны INFRA; иначе None."""
    if not text:
        return None
    m = SIG_RX.search(text)
    if m:
        return m.group(1)
    for sig, rx in INFRA:
        if rx.search(text):
            return sig
    return None


def is_station(sig):
    """Сбой станка (а не отказ правки: красный вердикт, код 1, rejected)."""
    return bool(sig) and (sig in LEGACY or bool(STATION_RX.match(sig)))


DEFAULT_TARGET = "claude/one"


def parse_title(title):
    """`train target=<t> ids=<ids> retry=<r>` / `s0 sha=<sha>` -> {k: v} (без retry) или None."""
    kv = dict(p.split("=", 1) for p in (title or "").split()[1:] if "=" in p)
    kv.pop("retry", None)
    return kv or None


def slug(target):
    return target.replace("/", "-")


def _t(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def _dur(r):
    a, b = _t(r.get("startedAt") or r.get("createdAt")), _t(r.get("updatedAt"))
    return (b - a).total_seconds() if a and b else None


def decide(runs, now=None, andon=False, andon_sigs=()):
    now = _t(now) if isinstance(now, str) else (now or datetime.now(timezone.utc))
    wf_of = lambda r: r.get("workflowName") or r.get("name") or "?"
    inp = lambda r: parse_title(r.get("displayTitle")) or {}
    tgt = lambda r: inp(r).get("target") or (r.get("inputs") or {}).get("target") or DEFAULT_TARGET
    key = lambda r: (wf_of(r), tgt(r))
    full = {}   # workflow -> длительности полных (успешных) прогонов, новые первыми
    for r in sorted(runs, key=lambda r: r.get("createdAt") or "", reverse=True):
        if r.get("status") == "completed" and r.get("conclusion") == "success" and _dur(r):
            full.setdefault(key(r), []).append(_dur(r))
    med = {w: statistics.median(d[:WINDOW]) for w, d in full.items() if len(d) >= MIN_SAMPLES}
    # медиана цели отдельно: median_s — у основной цели claude/one, остальные в medians
    tm = {}
    for (w, t), d in full.items():
        tm.setdefault(t, []).extend(d[:WINDOW])
    medians = {t: round(statistics.median(d)) for t, d in tm.items() if len(d) >= MIN_SAMPLES}
    median_s = medians.get(DEFAULT_TARGET)

    on = lambda t: andon is True or (isinstance(andon, (list, tuple)) and t in andon)  # Андон цели уже стоит
    acts = []
    def act(do, r, sig, why):
        parsed = parse_title(r.get("displayTitle"))
        a = {"do": do, "run_id": r.get("databaseId"), "workflow": wf_of(r),
             "inputs": parsed or r.get("inputs") or {}, "sig": sig, "why": why}
        if do == "andon_on":
            a["target"] = tgt(r)
            a["andon_file"] = "run/ANDON" if a["target"] == DEFAULT_TARGET else "run/ANDON-" + slug(a["target"])
        if not parsed and do in ("dispatch", "andon_on"):
            a["why"] += "; имя запуска без разбора (старый формат), входов нет"
        acts.append(a)

    by_wf = {}
    for r in sorted(runs, key=lambda r: r.get("createdAt") or "", reverse=True):
        by_wf.setdefault(key(r), []).append(r)
    for (wf, tg), rs in by_wf.items():
        m = med.get((wf, tg))
        # 1. зависание
        if m:
            for r in rs:
                if r.get("status") in ("in_progress", "queued"):
                    el = (now - _t(r.get("startedAt") or r["createdAt"])).total_seconds()
                    if el > FACTOR * m:
                        why = f"идёт {el:.0f} с > {FACTOR}x медианы {m:.0f} с"
                        done = [x for x in rs if x.get("status") == "completed"]
                        prev = done[0] if done else None
                        if prev and prev.get("conclusion") == "cancelled" and (_dur(prev) or 0) > FACTOR * m:
                            act("cancel", r, "hang", why)
                            if not on(tg):
                                act("andon_on", r, "hang", "зависание второй раз подряд: " + why)
                        else:
                            act("cancel", r, "hang", why)
                            act("dispatch", r, "hang", why)
        # 2. подпись сбоя станка у последнего завершённого запуска
        done = [r for r in rs if r.get("status") == "completed"]
        # 2а. битый workflow: два подряд startup_failure у train/s0 -> откат (один раз на подпись)
        if wf.lower() in ROLLBACK_WF and len(done) >= 2 and all(x.get("conclusion") == "startup_failure" for x in done[:2]):
            bsig = "station_broken:" + wf
            if bsig not in andon_sigs and not any(x["do"] == "rollback" and x["sig"] == bsig for x in acts):
                act("rollback", done[0], bsig, "два запуска подряд startup_failure: workflow не стартует")
            continue
        if not done or done[0].get("conclusion") not in FAILED:
            continue
        last = done[0]
        sig = classify(last.get("log", ""))
        if not is_station(sig):
            continue  # красный по существу / отказ правки: Андон не включаем
        prev_sig = classify(done[1].get("log", "")) if len(done) > 1 and done[1].get("conclusion") in FAILED else None
        again = prev_sig == sig or ((last.get("attempt") or 1) > 1 and sig in LEGACY)
        if again:
            if not on(tg) and sig not in andon_sigs:
                act("andon_on", last, sig, "та же подпись в двух последних неуспешных запусках подряд")
        elif sig in LEGACY:
            act("rerun_failed", last, sig, "сбой инфраструктуры, один повтор")
    return {"actions": acts, "median_s": median_s, "medians": medians}


def main(argv):
    try:
        data = json.load(open(argv[1], encoding="utf-8") if len(argv) > 1 and argv[1] != "-" else sys.stdin)
        runs, now, andon, asigs = (data, None, False, ()) if isinstance(data, list) else \
            (data["runs"], data.get("now"), data.get("andon"), data.get("andon_sigs") or ())
        print(json.dumps(decide(runs, now, andon, asigs), ensure_ascii=False))
        return 0
    except Exception as e:  # внутренний сбой
        print(f"watchdog internal error: {type(e).__name__}: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv))
