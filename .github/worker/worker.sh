#!/usr/bin/env bash
# Воркер станка: карточка -> Aider (через LiteLLM, лестница моделей) -> дифф -> узкие тесты. Вызывается из worker.yml.
# Среда: GITHUB_WORKSPACE (w/ - файлы воркера, target/ - дерево цели на SHA базы), RUNNER_TEMP, CARD_JSON, TARGET, BASE_SHA, HINT_PATCH, ORDER, GROUP, DRILL.
set -uo pipefail
W="$GITHUB_WORKSPACE"; T="$RUNNER_TEMP"; WK="$W/w/.github/worker"; TG="$W/target"; OUT="$W/_out"; mkdir -p "$OUT"
scrub() { sed -E 's/(sk-|AIza|Bearer |Basic |sk-or-v1-)[A-Za-z0-9_=+\/.-]{6,}/\1***/g'; }
export PYTHONDONTWRITEBYTECODE=1
PS=(":(exclude,glob)**/__pycache__/**" ":(exclude,glob)**/*.pyc" ":(exclude,glob).pytest_cache/**" ":(exclude,glob).aider*")
t0=$(date +%s); stamp() { echo "[t+$(( $(date +%s) - t0 ))s] $*"; }
fail() { echo "::error::sig=$1"; echo "sig=$1" > "$OUT/FAILED"; }
printf '%s' "$CARD_JSON" > "$OUT/card.json"; printf '%s' "${HINT_PATCH:-}" > "$OUT/hint.patch"
python3 -I "$WK/card2task.py" --card "$OUT/card.json" --tree "$TG" --hint "$OUT/hint.patch" --task "$OUT/task.txt" --meta "$OUT/meta.json" || { fail card:bad_card; exit 1; }
ID=$(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1]))["id"])' "$OUT/meta.json")
echo "card=$ID target=$TARGET base=$BASE_SHA drill=${DRILL:-none}"
cd "$TG" || exit 1
ORIG_BASE="$BASE_SHA"
git config user.email worker@example.invalid; git config user.name worker
# слой под правку (например KIT_tests: помощники тестов, ещё не влитые в цель): применяем и фиксируем локально, дифф считается от него
if [ -n "${OVERLAY_PATCH:-}" ]; then
  printf '%s' "$OVERLAY_PATCH" > "$OUT/overlay.patch"
  if git apply "$OUT/overlay.patch"; then git add -A && git commit -qm overlay && BASE_SHA=$(git rev-parse HEAD); echo "слой применён, дифф от $BASE_SHA"; else fail card:overlay_failed; exit 1; fi
fi
# предпосылка (карточка PRE_*): правка, без которой патчи карточек не ложатся на цель; применяется и фиксируется после слоя, дифф считается от неё
if [ -n "${PRE_PATCH:-}" ]; then
  printf '%s' "$PRE_PATCH" > "$OUT/pre.patch"
  if git apply "$OUT/pre.patch"; then git add -A && git commit -qm pre && BASE_SHA=$(git rev-parse HEAD); echo "предпосылка применена, дифф от $BASE_SHA"; else fail card:pre_failed; exit 1; fi
fi
# ступень 0 - без модели: исходный патч как есть, 3-way (его же файлы тестов - в нём). Узкие тесты зелёные = готово без единого вызова модели.
STAGE0=no
if [ -s "$OUT/hint.patch" ] && [ "${STAGE0_OFF:-}" != 1 ]; then
  if git apply --3way "$OUT/hint.patch" 2> "$OUT/stage0.err"; then
    mapfile -t T0 < <(python3 -I -c 'import json,sys,os;print(chr(10).join(f for f in json.load(open(sys.argv[1]))["test_files"] if os.path.isfile(f)))' "$OUT/meta.json")
    if [ ${#T0[@]} -gt 0 ]; then
      python3 -m venv "$T/vt" && "$T/vt/bin/pip" install --quiet --disable-pip-version-check "pytest==9.1.1" && { [ ! -f "$TG/.echo/requirements.txt" ] || "$T/vt/bin/pip" install --quiet --disable-pip-version-check -r "$TG/.echo/requirements.txt"; }
      "$T/vt/bin/python" -m pytest -q "${T0[@]}" > "$OUT/stage0.tests.txt" 2>&1; r0=$?; echo "ступень 0 (git apply --3way): тесты rc=$r0"; tail -3 "$OUT/stage0.tests.txt"
      [ "$r0" = 0 ] && STAGE0=yes
    fi
  else echo "ступень 0: git apply --3way не лёг: $(head -c 300 "$OUT/stage0.err")"; fi
  if [ "$STAGE0" = no ]; then git reset -q --hard HEAD; git clean -fdq; fi
fi
# тесты из подсказки (только файлы test_files_added): без них нечем проверять
if [ -s "$OUT/hint.patch" ] && [ "$STAGE0" != yes ]; then
  inc=(); for f in $(python3 -I -c 'import json,sys;print(" ".join(json.load(open(sys.argv[1]))["test_files_added"]))' "$OUT/meta.json"); do inc+=("--include=$f"); done
  [ ${#inc[@]} -gt 0 ] && { git apply "${inc[@]}" "$OUT/hint.patch" && echo "тесты подсказки применены" || echo "::warning::тесты подсказки не применились"; }
fi
mapfile -t CODE < <(python3 -I -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1]))["code_files"]))' "$OUT/meta.json")
mapfile -t TFILES < <(python3 -I -c 'import json,sys,os;print("\n".join(f for f in json.load(open(sys.argv[1]))["test_files"] if os.path.isfile(f)))' "$OUT/meta.json")
[ ${#CODE[@]} -eq 0 ] && { fail card:no_code_files; exit 1; }
[ ${#TFILES[@]} -eq 0 ] && { fail card:no_tests; exit 1; }
READ=(); for f in "${TFILES[@]}"; do READ+=(--read "$f"); done

if [ "$STAGE0" = yes ]; then
  : > "$OUT/preflight.jsonl"; : > "$OUT/$ID.usage.jsonl"; PSECS=0; rc=0; a0=$(date +%s.%N); a1=$a0
  while IFS= read -r f; do b=${f##*/}; case "$b" in *.*) ;; *) rm -f -- "$f";; esac; done < <(git ls-files --others --exclude-standard)
  git add -N -- . "${PS[@]}" 2>/dev/null; git diff "$BASE_SHA" -- . "${PS[@]}" > "$OUT/$ID.patch"
  cp "$OUT/stage0.tests.txt" "$OUT/$ID.tests.txt"; prc=0
  git worktree add -q --detach "$T/vw" "$ORIG_BASE" && ( cd "$T/vw" && { [ ! -s "$OUT/overlay.patch" ] || { git apply "$OUT/overlay.patch" && git add -A && git commit -qm o; }; } && { [ ! -s "$OUT/pre.patch" ] || git apply "$OUT/pre.patch"; } && git apply --check "$OUT/$ID.patch" ) && APPLY=clean || APPLY=FAILED
  echo "apply-check на базе (слой + предпосылка + дифф): $APPLY"
  SOURCE="git-apply-3way" S0=1
else
# учение (проверка запасных): ломаем ровно один вход
case "${DRILL:-}" in
  wrongname) unset GIGACHAT_API_KEY ;;
  hang) sed 's#https://api.aistudio.giga.chat/v1#http://10.255.255.1:81/v1#' "$WK/litellm/config.yaml" > "$T/config.drill.yaml"; export LITELLM_CONFIG="$T/config.drill.yaml" ;;
  allbad) for n in GIGACHAT_API_KEY GEMINI_API_KEY GEMINI_API_KEY_2 GOOGLE_API_KEY OPENROUTER_API_KEY COHERE_API_KEY; do export "$n=invalid-drill"; done ;;
esac
export PYTHONPATH="$WK/litellm"
stamp "start_proxy"; bash "$WK/scripts/start_proxy.sh" 2>&1 || { fail infra:no_proxy; exit 1; }
[ -f "$TG/.echo/requirements.txt" ] && export EXTRA_REQ="$TG/.echo/requirements.txt"
# предполётная проверка лестницы: один короткий вызов группы coder (LiteLLM сам проходит запасных). Мёртвая лестница = сбой станка за минуты, а не зависание Aider.
stamp "preflight"; p0=$(date +%s.%N)
pc=$(curl -sS -m 290 -o "$T/pre.json" -w '%{http_code}' http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $(cat "$T/litellm.key")" -H 'Content-Type: application/json'   -d '{"model":"coder","messages":[{"role":"user","content":"Say ok"}],"max_tokens":8}') || pc=000
p1=$(date +%s.%N); PSECS=$(python3 -I -c 'import sys;print(round(float(sys.argv[2])-float(sys.argv[1]),1))' "$p0" "$p1")
mv "$T/usage.jsonl" "$OUT/preflight.jsonl" 2>/dev/null || : > "$OUT/preflight.jsonl"
python3 -I - "$OUT/preflight.jsonl" "$p0" <<'PY'
import json, sys
t0 = float(sys.argv[2])
for l in open(sys.argv[1], encoding="utf8"):
    if l.strip():
        r = json.loads(l); print("preflight", r["event"], r.get("model"), "code=", r.get("code"), "t_end=+%.1fs" % (r["t_end"] - t0), "|", (r.get("error") or "")[:200].replace(chr(10), " "))
PY
echo "preflight http=$pc secs=$PSECS"
if [ "$pc" != 200 ]; then head -c 400 "$T/pre.json" | scrub; echo; fail infra:no_motors; exit 1; fi
stamp "aider"; a0=$(date +%s.%N)
timeout 600 bash "$WK/scripts/run_aider.sh" "$OUT/task.txt" "${TFILES[*]}" "${READ[@]}" "${CODE[@]}" > "$OUT/aider.out.txt" 2>&1
rc=$?; a1=$(date +%s.%N)
scrub < "$OUT/aider.out.txt" > "$OUT/a.tmp"; mv "$OUT/a.tmp" "$OUT/$ID.aider.log"; rm -f "$OUT/aider.out.txt"
stamp "aider rc=$rc"; tail -25 "$OUT/$ID.aider.log"
cp "$T/usage.jsonl" "$OUT/$ID.usage.jsonl" 2>/dev/null || : > "$OUT/$ID.usage.jsonl"

# мусорные новые файлы без расширения (например "python" от забытого имени файла у модели) убираем
while IFS= read -r f; do b=${f##*/}; case "$b" in *.*) ;; *) echo "::warning::удалён мусорный файл $f"; rm -f -- "$f";; esac; done < <(git ls-files --others --exclude-standard)
git add -N -- . "${PS[@]}" 2>/dev/null; git diff "$BASE_SHA" -- . "${PS[@]}" > "$OUT/$ID.patch"
# сверка: дифф ложится на базу (с тем же слоем) без правок
git worktree add -q --detach "$T/vw" "$ORIG_BASE" && ( cd "$T/vw" && { [ ! -s "$OUT/overlay.patch" ] || { git apply "$OUT/overlay.patch" && git add -A && git commit -qm o; }; } && { [ ! -s "$OUT/pre.patch" ] || git apply "$OUT/pre.patch"; } && git apply --check "$OUT/$ID.patch" ) && APPLY=clean || APPLY=FAILED
echo "apply-check на базе (слой + предпосылка + дифф): $APPLY"
stamp "узкие тесты"; "$T/va/bin/python" -m pytest -q "${TFILES[@]}" > "$OUT/$ID.tests.txt" 2>&1; prc=$?; tail -5 "$OUT/$ID.tests.txt"

fi
S0="${S0:-0}" APPLY="$APPLY" PSECS="$PSECS" ORDER="${ORDER:-0}" GROUP="${GROUP:-aider}" RC=$rc PRC=$prc A0=$a0 A1=$a1 python3 -I - "$OUT" "$ID" <<'PY' | tee "$OUT/$ID.summary.txt"
import json, os, re, sys, collections
out, cid = sys.argv[1], sys.argv[2]
meta = json.load(open(f"{out}/meta.json", encoding="utf8"))
rows = [json.loads(l) for l in open(f"{out}/{cid}.usage.jsonl", encoding="utf8") if l.strip()]
ok = [r for r in rows if r["event"] == "ok"]; bad = [r for r in rows if r["event"] == "fail"]
a0 = float(os.environ["A0"]); a1 = float(os.environ["A1"])
models = collections.Counter(r.get("model") for r in ok)
model = ok[0].get("model") if ok else None
patch = open(f"{out}/{cid}.patch", encoding="utf8", errors="replace").read()
files = re.findall(r"^diff --git a/(\S+) b/", patch, flags=re.M)
newf = re.findall(r"^diff --git a/(\S+) b/\S+" + chr(10) + "new file mode", patch, flags=re.M)
tf = set(meta["test_files_added"]) | {f for f in newf if f.startswith("tests/")}; code = [f for f in files if f not in tf and not f.startswith("tests/")]
tl = open(f"{out}/{cid}.tests.txt", encoding="utf8", errors="replace").read().strip().splitlines()
res = {"id": cid, "order": int(os.environ["ORDER"]), "source": ("git-apply-3way" if os.environ.get("S0") == "1" else f"aider:{model}"), "affected_tests": meta["tests"] or meta["test_files"],
       "code_files": code, "test_files_added": sorted(tf & set(files)), "group": os.environ["GROUP"], "note": "",
       "narrow_tests": {"rc": int(os.environ["PRC"]), "summary": tl[-1] if tl else ""},
       "requests": len(rows), "ok_calls": len(ok), "failed_calls": len(bad), "models": dict(models),
       "tokens": [sum((r.get("tokens") or [0, 0])[0] or 0 for r in ok), sum((r.get("tokens") or [0, 0])[1] or 0 for r in ok)],
       "aider_secs": round(a1 - a0, 1), "first_ok_after_s": round(ok[0]["t_end"] - a0, 1) if ok else None,
       "first_fail_after_s": round(bad[0]["t_end"] - a0, 1) if bad else None, "aider_rc": int(os.environ["RC"]), "diff_bytes": len(patch), "apply_check": os.environ["APPLY"], "preflight_secs": float(os.environ.get("PSECS", 0)), "preflight_attempts": [{"model": r.get("model"), "event": r["event"], "code": r.get("code"), "secs": r["secs"]} for r in (json.loads(l) for l in open(f"{out}/preflight.jsonl", encoding="utf8") if l.strip())]}
json.dump(res, open(f"{out}/{cid}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ("id", "source", "requests", "ok_calls", "failed_calls", "models", "tokens", "aider_secs", "first_ok_after_s", "first_fail_after_s", "narrow_tests", "code_files")}, ensure_ascii=False))
for r in bad: print("FAIL", r.get("model"), "code=", r.get("code"), "secs=", r["secs"], "|", (r.get("error") or "")[:300].replace("\n", " "))
open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a").write(f"card_id={cid}\nok={'true' if (ok or os.environ.get('S0') == '1') and res['narrow_tests']['rc'] == 0 and patch.strip() else 'false'}\nmodel={model}\nrequests={len(rows)}\n")
PY
if grep -rEl '(AIza[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{16,}|Bearer [A-Za-z0-9._-]{16,})' "$OUT"; then echo "::error::sig=infra:secret_in_artifacts"; rm -rf "${OUT:?}"/*; exit 1; fi
if [ "${S0:-0}" != 1 ] && ! grep -q '"ok"' "$OUT/$ID.usage.jsonl" 2>/dev/null; then fail infra:no_motors; exit 1; fi
[ -s "$OUT/$ID.patch" ] || { fail card:no_diff; exit 1; }
[ "$APPLY" = clean ] || { fail card:patch_not_applicable; exit 1; }
[ "$prc" = 0 ] || { fail card:tests_red; exit 1; }
exit 0
