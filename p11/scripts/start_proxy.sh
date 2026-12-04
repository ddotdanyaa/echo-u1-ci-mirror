#!/usr/bin/env bash
# Поднять LiteLLM-прокси в задании (свой venv) и дождаться готовности.
# Вход: окружение `agents` (ключи); GigaChat-токен подхватывается из файла $RUNNER_TEMP/giga/env, если giga_token.sh выполнен (в этом же шаге или раньше).
# Необязательно: LITELLM_CONFIG (по умолчанию litellm/config.yaml), LITELLM_VERSION (по умолчанию закреплена ниже).
# Выход: ключ прокси в файле $RUNNER_TEMP/litellm.key (работает в одном шаге и между шагами), журнал попыток $RUNNER_TEMP/usage.jsonl.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
T="${RUNNER_TEMP:-/tmp}"
LITELLM_VERSION="${LITELLM_VERSION:-1.112.2}"
umask 077
if [ -s "$T/litellm.key" ]; then LITELLM_MASTER_KEY="$(cat "$T/litellm.key")"
else LITELLM_MASTER_KEY="${LITELLM_MASTER_KEY:-sk-$(openssl rand -hex 16)}"; printf '%s' "$LITELLM_MASTER_KEY" > "$T/litellm.key"; fi
export LITELLM_MASTER_KEY
echo "::add-mask::$LITELLM_MASTER_KEY"
echo "LITELLM_MASTER_KEY=$LITELLM_MASTER_KEY" >> "${GITHUB_ENV:-/dev/null}"
if [ -s "$T/giga/env" ]; then set -a; . "$T/giga/env"; set +a; fi
export USAGE_LOG="$T/usage.jsonl"; : > "$USAGE_LOG"
export PYTHONPATH="$here/litellm${PYTHONPATH:+:$PYTHONPATH}"   # usage_log.py
python3 -m venv "$T/vl"
"$T/vl/bin/pip" install --quiet --disable-pip-version-check "litellm[proxy]==${LITELLM_VERSION}"
nohup "$T/vl/bin/litellm" --config "${LITELLM_CONFIG:-$here/litellm/config.yaml}" --host 127.0.0.1 --port 4000 > "$T/litellm.log" 2>&1 &
for i in $(seq 1 60); do
  if curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1; then echo "litellm готов за ${i} c"; exit 0; fi
  sleep 1
done
echo "::error::litellm не поднялся за 60 с (код 3: инфраструктура)"; tail -n 20 "$T/litellm.log" | sed -E 's/(sk-|AIza)[A-Za-z0-9_-]+/***/g'; exit 3
