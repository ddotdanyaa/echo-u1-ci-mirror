"""Итог карточки -> <ID>.json (формат queue/ready + показатели прогона). Окружение: STATUS, APPLY, PSECS, ORDER, GROUP, S0, PASSES, TIER, A0, A1, NB_JSON, MISSING_JSON, BASE_SIG, REASON. Аргументы: out_dir id."""
import collections, json, os, re, sys
out, cid = sys.argv[1:3]
E = os.environ
meta = json.load(open(f"{out}/meta.json", encoding="utf8"))
try: card = json.load(open(f"{out}/card.json", encoding="utf8"))
except (OSError, ValueError): card = {}
def rd(p, d):
    try: return open(p, encoding="utf8", errors="replace").read()
    except OSError: return d
rows = [json.loads(l) for l in rd(f"{out}/{cid}.usage.jsonl", "").splitlines() if l.strip()]
ok = [r for r in rows if r["event"] == "ok"]; bad = [r for r in rows if r["event"] == "fail"]
a0 = float(E.get("A0") or 0); a1 = float(E.get("A1") or 0)
models = collections.Counter(r.get("model") for r in ok)
model = ok[0].get("model") if ok else None
patch = rd(f"{out}/{cid}.patch", "")
files = re.findall(r"^diff --git a/(\S+) b/", patch, flags=re.M)
newf = re.findall(r"^diff --git a/(\S+) b/\S+" + chr(10) + "new file mode", patch, flags=re.M)
tf = set(meta["test_files_added"]) | {f for f in newf if f.startswith("tests/") or f.startswith(meta["test_path"].rsplit("/", 1)[0] + "/")}
code = [f for f in files if f not in tf and not f.startswith("tests/")]
tl = rd(f"{out}/{cid}.tests.txt", "").strip().splitlines()
order = int(E["ORDER"]) if str(E.get("ORDER", "")).strip().lstrip("-").isdigit() and E.get("ORDER") != "" else int(meta.get("order") or 0)
res = {"id": cid, "order": order, "status": E["STATUS"], "reason": E.get("REASON", ""),
       "source": "git-apply-3way" if E.get("S0") == "1" else (f"aider:{model}" if model else "none"),
       "source_row": meta.get("source_row"), "mode": meta["mode"],
       "affected_tests": meta["tests"] or meta["test_files"] or ([meta["test_path"]] if meta["mode"] == "card" else []),
       "code_files": code, "test_files_added": sorted(tf & set(files)), "group": E.get("GROUP", "aider"), "note": card.get("note") or "",
       "narrow_tests": {"rc": int(E.get("PRC", 1)), "summary": tl[-1] if tl else ""},
       "missing": json.loads(E.get("MISSING_JSON") or "[]"), "base_signature": E.get("BASE_SIG", ""), "neighbors": json.loads(E.get("NB_JSON") or "{}"),
       "passes": int(E.get("PASSES") or 0), "tier_final": E.get("TIER", "coder"),
       "requests": len(rows), "ok_calls": len(ok), "failed_calls": len(bad), "models": dict(models),
       "tokens": [sum((r.get("tokens") or [0, 0])[0] or 0 for r in ok), sum((r.get("tokens") or [0, 0])[1] or 0 for r in ok)],
       "aider_secs": round(a1 - a0, 1), "first_ok_after_s": round(ok[0]["t_end"] - a0, 1) if ok and a0 else None,
       "first_fail_after_s": round(bad[0]["t_end"] - a0, 1) if bad and a0 else None,
       "diff_bytes": len(patch), "apply_check": E.get("APPLY", ""), "preflight_secs": float(E.get("PSECS") or 0), "requires": card.get("requires"), "class": E.get("CLASS", ""), "contract": E.get("CONTRACT", "")}
json.dump(res, open(f"{out}/{cid}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ("id", "status", "reason", "source", "mode", "requests", "ok_calls", "failed_calls", "models", "tokens", "passes", "tier_final", "missing", "narrow_tests", "neighbors", "code_files", "test_files_added", "apply_check")}, ensure_ascii=False))
for r in bad: print("FAIL", r.get("model"), "code=", r.get("code"), "secs=", r["secs"], "|", (r.get("error") or "")[:300].replace(chr(10), " "))
go = open(E.get("GITHUB_OUTPUT", "/dev/null"), "a")
go.write(f"card_id={cid}\nstatus={E['STATUS']}\nok={'true' if E['STATUS'] == 'ready' else 'false'}\nmodel={model}\nrequests={len(rows)}\npasses={res['passes']}\ntier={res['tier_final']}\nmissing={','.join(res['missing'])[:300]}\n")
