#!/usr/bin/env bash
# Поднять LiteLLM-прокси в задании и дождаться готовности. Вход: окружение `agents` (ключи) + giga_token.sh выполнен.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
export LITELLM_MASTER_KEY="${LITELLM_MASTER_KEY:-sk-$(openssl rand -hex 16)}"
echo "::add-mask::$LITELLM_MASTER_KEY"
echo "LITELLM_MASTER_KEY=$LITELLM_MASTER_KEY" >> "${GITHUB_ENV:-/dev/null}"
# Версия закреплена: uv lock задания (Р6). Здесь - пример для первой пробы.
python3 -m pip install --quiet "litellm[proxy]==${LITELLM_VERSION:?задать закреплённую версию}"
nohup litellm --config "$here/litellm/config.yaml" --host 127.0.0.1 --port 4000 > "${RUNNER_TEMP:-/tmp}/litellm.log" 2>&1 &
for i in $(seq 1 60); do
  if curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1; then echo "litellm готов за ${i} c"; exit 0; fi
  sleep 1
done
echo "::error::litellm не поднялся за 60 с (код 3: инфраструктура)"; tail -n 20 "${RUNNER_TEMP:-/tmp}/litellm.log" | sed -E 's/(sk-|AIza)[A-Za-z0-9_-]+/\1***/g'; exit 3
