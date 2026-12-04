#!/usr/bin/env bash
# Проба стыка карточка -> Aider -> LiteLLM -> тест. Режим: live (ключи окружения agents) | mock (самопроверка без ключей).
set -uo pipefail
MODE="${1:?live|mock}"
W="$GITHUB_WORKSPACE"; T="$RUNNER_TEMP"; OUT="$W/_out"; mkdir -p "$OUT"
scrub() { sed -E 's/(sk-|AIza|Bearer |Basic |sk-or-v1-)[A-Za-z0-9_=+\/.-]{6,}/\1***/g'; }
t0=$(date +%s); stamp() { echo "[t+$(( $(date +%s) - t0 ))s] $*"; }
cd "$W"; git config user.email probe@example.invalid; git config user.name probe
python -m pip install -q pytest==9.1.1 2>&1 | tail -1
stamp "pytest BEFORE"; python -m pytest -q 2>&1 | tail -4

if [ "$MODE" = live ]; then
  stamp "giga_token.sh"; bash p11/scripts/giga_token.sh 2>&1; echo "giga_token rc=$?"
else
  export LITELLM_CONFIG="$W/p11/litellm/config.mock.yaml"
fi
stamp "start_proxy.sh"; bash p11/scripts/start_proxy.sh 2>&1; echo "start_proxy rc=$?"
stamp "run_aider.sh"; a0=$(date +%s)
timeout 900 bash p11/scripts/run_aider.sh probe/card.txt tests/test_toy.py::test_mean_known_red --read tests/test_toy.py toyproj/core.py > "$OUT/aider.out.txt" 2>&1
rc=$?; a1=$(date +%s)
scrub < "$OUT/aider.out.txt" > "$OUT/a.tmp"; mv "$OUT/a.tmp" "$OUT/aider.out.txt"
stamp "run_aider rc=$rc wall(with installs)=$((a1-a0))s"
echo "----- aider output (tail 50)"; tail -50 "$OUT/aider.out.txt"
stamp "pytest AFTER (venv Aider)"; "$T/va/bin/python" -m pytest -q 2>&1 | tail -4; prc=${PIPESTATUS[0]}
git diff -- toyproj tests > "$OUT/diff.patch"; echo "----- diff"; cat "$OUT/diff.patch"
git status --porcelain
cp "$T/usage.jsonl" "$OUT/usage.jsonl" 2>/dev/null
python3 -I - "$OUT/usage.jsonl" "$OUT/aider.out.txt" <<'PY' | tee "$OUT/summary.txt"
import json, sys, collections
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf8") if l.strip()] if __import__("os").path.exists(sys.argv[1]) else []
ok = [r for r in rows if r["event"] == "ok"]; bad = [r for r in rows if r["event"] == "fail"]
print(f"attempts_at_proxy={len(rows)} ok={len(ok)} fail={len(bad)}")
print("answered_models:", dict(collections.Counter(r.get("answered_model") or r.get("model") for r in ok)))
print("tokens(prompt,completion) per ok:", [r.get("tokens") for r in ok])
print("secs per ok:", [r["secs"] for r in ok])
for r in bad: print("FAIL", r.get("model"), "group=", r.get("group"), "code=", r.get("code"), "secs=", r["secs"], "body:", r.get("error"))
for l in open(sys.argv[2], encoding="utf8"):
    if l.startswith("Tokens:"): print("aider:", l.strip())
PY
echo "----- litellm.log: цепочка запасных (очищено, 60 строк)"; grep -iE "fallback|cooldown|exception|error|Rate|429|401|403|404" "$T/litellm.log" | scrub | cut -c1-350 | head -60
# Проба групп по одной (после карточки, чтобы не вошла в её счёт): код, ответившая модель, тело отказа без ключей
echo "----- проба групп (по одному запросу, без запасных)"
for g in giga gemini-flash gemini-flash-lite gemma openrouter-free cohere; do
  k=$(cat "$T/litellm.key"); c=$(curl -sS -m 90 -o "$T/g.json" -w '%{http_code}' http://127.0.0.1:4000/v1/chat/completions     -H "Authorization: Bearer $k" -H 'Content-Type: application/json'     -d "{\"model\":\"$g\",\"messages\":[{\"role\":\"user\",\"content\":\"Say ok\"}],\"max_tokens\":8,\"fallbacks\":[],\"num_retries\":0}" 2>&1) || c="curl-fail"
  echo "$g http=$c $(python3 -I -c 'import json,sys
try:
  d=json.load(open(sys.argv[1])); print("model=",d.get("model"),"|",str(d.get("error") or "")[:350].replace(chr(10)," "))
except Exception as e: print("no-json")' "$T/g.json" | scrub)"
done
echo "mode=$MODE aider_rc=$rc pytest_after_rc=$prc wall_aider_s=$((a1-a0))" | tee -a "$OUT/summary.txt"
if grep -rEl '(AIza[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{16,}|Bearer [A-Za-z0-9._-]{16,})' "$OUT"; then echo "::error::в артефактах похоже на ключ"; rm -rf "$OUT"/*; exit 1; fi
[ "$rc" = 0 ] && [ "$prc" = 0 ]
