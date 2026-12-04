#!/usr/bin/env bash
# Проба стыка карточка -> Aider -> LiteLLM -> тест. Режим: live (ключи окружения agents) | mock (без ключей).
set -uo pipefail
MODE="${1:?live|mock}"
W="$GITHUB_WORKSPACE"; T="$RUNNER_TEMP"; OUT="$W/_out"; mkdir -p "$OUT"
LITELLM_VERSION=1.112.2; AIDER_VERSION=0.86.2
scrub() { sed -E 's/(sk-|AIza|Bearer |Basic |sk-or-v1-)[A-Za-z0-9_=+\/.-]{6,}/\1***/g'; }
t0=$(date +%s); stamp() { echo "[t+$(( $(date +%s) - t0 ))s] $*"; }
export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 16)"; echo "::add-mask::$LITELLM_MASTER_KEY"

stamp "install litellm venv"; python -m venv "$T/vl" && "$T/vl/bin/pip" install -q "litellm[proxy]==$LITELLM_VERSION" 2>&1 | tail -3
stamp "install aider venv";   python -m venv "$T/va" && "$T/va/bin/pip" install -q "aider-chat==$AIDER_VERSION" pytest==8.3.5 ruff==0.12.0 2>&1 | tail -3
stamp "installed"
cd "$W"
git config user.email probe@example.invalid; git config user.name probe
stamp "pytest BEFORE"; "$T/va/bin/python" -m pytest -q 2>&1 | tail -5

if [ "$MODE" = live ]; then
  stamp "giga_token.sh"; PATH="$T/va/bin:$PATH" bash p11/scripts/giga_token.sh 2>&1 | scrub; echo "giga_token rc=${PIPESTATUS[0]}"
  # GITHUB_ENV доступен только следующим шагам: подхватить значения из него в этом шаге
  while IFS='=' read -r k v; do case "$k" in GIGACHAT_ACCESS_TOKEN|GIGACHAT_CA_BUNDLE) export "$k=$v";; esac; done < "$GITHUB_ENV"
else
  cp p11/litellm/config.mock.yaml p11/litellm/config.yaml
fi

stamp "start_proxy.sh"
PATH="$T/vl/bin:$PATH" LITELLM_VERSION=$LITELLM_VERSION bash p11/scripts/start_proxy.sh 2>&1 | scrub; echo "start_proxy rc=${PIPESTATUS[0]}"
stamp "proxy up?"; curl -fsS -m 3 http://127.0.0.1:4000/health/liveliness | head -c 100; echo

EXTRA=()
[ "$MODE" = mock ] && EXTRA=(--edit-format diff)
stamp "run_aider.sh"
a0=$(date +%s)
PATH="$T/va/bin:$PATH" AIDER_VERSION=$AIDER_VERSION timeout 600 bash p11/scripts/run_aider.sh probe/card.txt tests/test_toy.py::test_mean_known_red \
  --read tests/test_toy.py "${EXTRA[@]}" toyproj/core.py > "$OUT/aider.out.txt" 2>&1
rc=$?; a1=$(date +%s)
stamp "run_aider rc=$rc, aider+install wall=$((a1-a0))s"
scrub < "$OUT/aider.out.txt" > "$OUT/aider.out.clean.txt"; mv "$OUT/aider.out.clean.txt" "$OUT/aider.out.txt"
echo "----- aider output (tail 60)"; tail -60 "$OUT/aider.out.txt"

stamp "pytest AFTER"; "$T/va/bin/python" -m pytest -q 2>&1 | tail -5
git diff -- toyproj tests > "$OUT/diff.patch"; echo "----- diff"; cat "$OUT/diff.patch"
git status --porcelain

{
  echo "mode=$MODE aider_rc=$rc wall_s=$((a1-a0))"
  echo "requests_by_aider(TO LLM)=$(grep -c '^TO LLM' /tmp/aider/llm.history 2>/dev/null)"
  echo "requests_at_proxy(200)=$(grep -c 'chat/completions.*200' "$T/litellm.log" 2>/dev/null)  total_posts=$(grep -c 'chat/completions' "$T/litellm.log" 2>/dev/null)"
  echo "models_in_responses:"; grep -oE '"model": ?"[^"]+"' /tmp/aider/llm.history 2>/dev/null | sort | uniq -c
  echo "tokens:"; grep -oE '"(prompt|completion|total)_tokens": ?[0-9]+' /tmp/aider/llm.history 2>/dev/null | sort | uniq -c
  echo "aider token lines:"; grep -E 'Tokens:' "$OUT/aider.out.txt"
} | tee "$OUT/summary.txt"
echo "----- litellm log: errors (sanitized, head 40)"
grep -iE 'error|exception|429|401|403|cooldown|fallback|timeout' "$T/litellm.log" 2>/dev/null | scrub | cut -c1-400 | head -40

if grep -rEl '(AIza[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{16,}|Bearer [A-Za-z0-9._-]{16,})' "$OUT"; then echo "::error::в артефактах похоже на ключ"; rm -f "$OUT"/aider.out.txt; exit 1; fi
[ "$rc" = 0 ]
