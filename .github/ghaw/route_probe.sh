#!/bin/bash
# fac-193: синтетическая проба маршрута ключей. A - по ключу Gemini напрямую (какие модели ещё с квотой);
# B - 60 с параллельной нагрузки через настоящий прокси LiteLLM с .github/litellm/config.yaml (как в воркере).
set +e; set -uo pipefail
T="${RUNNER_TEMP:-/tmp}"; W=/tmp/route; mkdir -p "$W"; cd "$W"
echo "=== A) Gemini по ключам напрямую ==="
for kn in GEMINI_API_KEY GEMINI_API_KEY_2; do
  K="${!kn:-}"; [ -n "$K" ] || { echo "$kn: пусто"; continue; }
  for m in gemini-3.5-flash-lite gemini-3.5-flash gemini-3.1-flash-lite gemini-3-flash-preview gemini-3.8-flash gemini-3.6-flash gemma-4-31b-it gemma-4-26b-a4b-it; do
    c=$(curl -s -m 60 -o r.json -w "%{http_code}" "https://generativelanguage.googleapis.com/v1beta/models/$m:generateContent" -H "x-goog-api-key: $K" -H 'content-type: application/json' -d '{"contents":[{"parts":[{"text":"say ok"}]}]}')
    q=""; [ "$c" = 429 ] && q=$(jq -r '[.error.details[]?.violations[]? | "quotaId=\(.quotaId) quotaValue=\(.quotaValue // "-")"] | unique | join("; ")' r.json 2>/dev/null)
    echo "A $kn $m http=$c $(jq -r '.error.message // empty' r.json 2>/dev/null | tr '\n' ' ' | cut -c1-120) $q"
    sleep 1
  done
done

echo "=== B) прокси LiteLLM ==="
python3 -m venv "$T/vl" && "$T/vl/bin/pip" install -q --disable-pip-version-check "litellm[proxy]==1.112.2" || { echo "pip не прошёл"; exit 1; }
cp "$GITHUB_WORKSPACE/.github/litellm/config.yaml" "$W/litellm.yaml"
# fac-185 (09.12): проба предела GigaChat на машину под боевой нагрузкой - rpm развёртываний coder GigaChat из входа пробы (по умолчанию как в config.yaml)
[ -n "${PROBE_RPM:-}" ] && sed -i -E "s/timeout: 240, rpm: [0-9]+, cooldown_time: 15, order: 1/timeout: 240, rpm: ${PROBE_RPM}, cooldown_time: 15, order: 1/" "$W/litellm.yaml"
grep -A1 'model_name: coder' "$W/litellm.yaml" | grep -oE 'GIGACHAT_API_KEY[_A-Z0-9]*, timeout: [0-9]+, rpm: [0-9]+' | head -3
"$T/vl/bin/python" -I "$GITHUB_WORKSPACE/.github/litellm/keys_filter.py" "$W/litellm.yaml" || { echo "keys_filter не прошёл"; exit 1; }
export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 16)"; echo "::add-mask::$LITELLM_MASTER_KEY"
LITELLM_LOG=INFO nohup "$T/vl/bin/litellm" --config "$W/litellm.yaml" --host 127.0.0.1 --port 4000 > "$T/litellm.log" 2>&1 &
disown
for i in $(seq 1 60); do curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1 && { echo "litellm готов за $i c"; break; }; sleep 1; done

# промпт ~2000 токенов (повтор предложения), max_tokens 16
# fac-185: размер промпта и длительность - входы пробы (боевой Aider шлёт 25-86 тыс. токенов; 220 повторов ~ 2000 токенов)
# промпт - файлом: аргумент командной строки Linux не длиннее 128 КиБ (MAX_ARG_STRLEN), 3300 повторов ~370 КиБ давали пустое тело и 400 (пробы 48182119339/48182124402)
python3 -c 'import sys;print(("Кошка сидит на подоконнике и смотрит на дождь за окном. " * int(sys.argv[1])) + " Ответь одним словом: ок.")' "${PROBE_WORDS:-220}" > "$W/prompt.txt"
echo "промпт: $(wc -c < "$W/prompt.txt") байт"
START=$(date +%s); END=$((START+${PROBE_SECS:-60}))
client() {  # $1 имя клиента, $2 группа
  local n=$1 g=$2 i=0
  while [ "$(date +%s)" -lt "$END" ]; do
    i=$((i+1))
    # свой текст на каждый запрос: кэш прокси (cache: true) не подменяет ответ модели (проба 48170869159: 0,03 с ответы из кэша)
    jq -n --arg m "$g" --arg id "$n-$i " --rawfile t "$W/prompt.txt" '{model:$m,messages:[{role:"user",content:($id+$t)}],max_tokens:16}' > "body_${n}_$i.json"
    o=$(curl -s -m 150 -D "h_${n}_$i.txt" -o "r_${n}_$i.json" -w "%{http_code} %{time_total}" http://127.0.0.1:4000/v1/chat/completions \
        -H "Authorization: Bearer $LITELLM_MASTER_KEY" -H 'content-type: application/json' -d @"body_${n}_$i.json")
    mid=$(grep -i '^x-litellm-model-id:' "h_${n}_$i.txt" | head -1 | tr -d '\r' | awk '{print substr($2,1,8)}')
    ab=$(grep -i '^x-litellm-model-api-base:' "h_${n}_$i.txt" | head -1 | tr -d '\r' | awk '{print $2}')
    echo "$n $g $(( $(date +%s) - START )) $o ${mid:--} ${ab:--}" >> "res_$n.txt"
    case "$o" in 200*) ;; *) sleep 2;; esac   # мгновенный отказ роутера - не молотить сотнями строк
  done
}
for i in $(seq 1 "${PROBE_CODER:-3}"); do client c$i coder & done
if [ "${PROBE_GEMINI:-1}" = 1 ]; then client g1 gemma & client f1 gemini-flash-lite & client s1 strong & client p1 strong-pro & else client k1 giga & fi
wait   # прокси отвязан (disown), ждём только клиентов
cat res_*.txt > all.txt 2>/dev/null
echo "--- ответы клиентов (клиент группа t_с код время_с model-id api-base)"; cat all.txt
echo "--- пример тела ошибки по группам"; for g in coder gemma gemini-flash-lite strong strong-pro; do f=$(grep " $g " all.txt | grep -v ' 200 ' | head -1 | awk '{print $1}'); [ -n "$f" ] && { echo "$g:"; head -c 300 "$(ls -t r_${f}_*.json | tail -1)"; echo; }; done
python3 - <<'PY'
import collections, statistics
rows = [l.split() for l in open("all.txt") if l.strip()]
by = collections.defaultdict(list)
for r in rows:
    n, g, t, code, dur = r[0], r[1], int(r[2]), r[3], float(r[4])
    by[g].append((t // 60, code, dur, r[6] if len(r) > 6 else "-"))
def pct(v, p):
    v = sorted(v); return v[min(len(v) - 1, int(len(v) * p))] if v else float("nan")
print("\n| группа | минута | коды | n | p50 c | p90 c | api_base |")
print("|---|---|---|---|---|---|---|")
for g, v in by.items():
    for m in sorted({x[0] for x in v}):
        s = [x for x in v if x[0] == m]
        codes = dict(collections.Counter(x[1] for x in s))
        d = [x[2] for x in s]
        print(f"| {g} | {m} | {codes} | {len(s)} | {pct(d,.5):.1f} | {pct(d,.9):.1f} | {sorted({x[3] for x in s})} |")
PY
echo; echo "--- журнал прокси"
L="$T/litellm.log"
echo "RateLimitError строк: $(grep -c 'RateLimitError' "$L")"
echo "No deployments available: $(grep -c 'No deployments available' "$L")"
echo "собственный 429 GigaChat (Превышен): $(grep -c 'Превышен' "$L")"
echo "200 OK по моделям:"; grep -oE 'acompletion\(model=[^)]+\)[^"]{0,9}(200 OK|Exception( litellm\.[A-Za-z]+)?)' "$L" | sort | uniq -c | sort -rn | head -14
echo "GigaChat 200 OK по минутам (прокси, лимит машины <= 10):"
python3 -I -c 'import re,sys,collections as C;c=C.Counter(re.search(r"timestamp\W+[0-9-]+[T ](\d\d:\d\d)",l).group(1) for l in open(sys.argv[1],errors="replace") if "GigaChat" in l and "200 OK" in l and re.search(r"timestamp\W+[0-9-]+[T ](\d\d:\d\d)",l));[print(" ",t,n) for t,n in sorted(c.items())]' "$L"
echo "quotaId в журнале:"; grep -oE 'quotaId[^A-Za-z]{0,8}[A-Za-z_-]+' "$L" | sort | uniq -c | sort -rn | head
pkill -f "litellm --config" || true
# пустой зелёный прогон запрещён (самопочинка: правда - фактический итог): ни одного 200 у coder - проба красная (09.12: 400 на всех 1 100 запросах при зелёном итоге)
ok200=$(awk '$2=="coder" && $4 ~ /^200/' all.txt | wc -l); echo "coder 200: $ok200"
[ "$ok200" -gt 0 ] || { echo "::error::проба: у coder нет ни одного ответа 200"; exit 1; }
