#!/usr/bin/env bash
# Списки моделей с раннера: GigaChat AI Studio, Google (generateContent), OpenRouter (:free). Печатаются только коды и имена.
set -uo pipefail
T="${RUNNER_TEMP:-/tmp}"
echo "== GigaChat AI Studio /v1/models"
c=$(curl -sS -m 30 -o "$T/giga.json" -w '%{http_code}' -H "Authorization: Bearer $GIGACHAT_API_KEY" https://api.aistudio.giga.chat/v1/models) || c=curl-fail
echo "http=$c"; jq -r '.data[].id' "$T/giga.json" 2>/dev/null | sort
for n in GEMINI_API_KEY GEMINI_API_KEY_2 GOOGLE_API_KEY; do
  echo "== Google v1beta/models ($n)"
  c=$(curl -sS -m 30 -o "$T/g.json" -w '%{http_code}' -H "x-goog-api-key: ${!n}" 'https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000') || c=curl-fail
  echo "http=$c"
  [ "$n" = GEMINI_API_KEY ] && jq -r '.models[]|select(.supportedGenerationMethods|index("generateContent"))|.name' "$T/g.json" 2>/dev/null | sort
done
echo "== OpenRouter free"
c=$(curl -sS -m 30 -o "$T/or.json" -w '%{http_code}' https://openrouter.ai/api/v1/models) || c=curl-fail
echo "http=$c"; jq -r '.data[].id|select(endswith(":free"))' "$T/or.json" 2>/dev/null | sort
