#!/usr/bin/env bash
# Токен OAuth GigaChat и корневой сертификат Минцифры - внутри задания GitHub Actions. Владелец не нужен.
# Вход (окружение `agents`): GIGACHAT_API_KEY (ключ авторизации, base64 от client_id:secret).
# Выход: в $GITHUB_ENV пишутся GIGACHAT_ACCESS_TOKEN и GIGACHAT_CA_BUNDLE; токен и ключ в журнал не попадают.
# Токен живёт около 30 минут: задание, которое идёт дольше, вызывает скрипт повторно и перезапускает прокси.
set -euo pipefail
: "${GIGACHAT_API_KEY:?GIGACHAT_API_KEY не задан}"
: "${GITHUB_ENV:?скрипт рассчитан на задание Actions}"
: "${RUNNER_TEMP:?}"
umask 077
d="$RUNNER_TEMP/giga"; mkdir -p "$d"

# 1. Корневой сертификат Минцифры (публичный). Качаем по https, проверяем, что это именно он.
curl --fail --silent --show-error --location --max-time 30 --retry 2 \
  -o "$d/root.cer" https://gu-st.ru/content/Other/doc/russian_trusted_root_ca.cer
if ! openssl x509 -in "$d/root.cer" -out "$d/root.pem" 2>/dev/null; then
  openssl x509 -inform DER -in "$d/root.cer" -out "$d/root.pem"
fi
openssl x509 -in "$d/root.pem" -noout -subject | grep -qi "Russian Trusted Root CA" \
  || { echo "::error::скачанный файл не похож на корневой сертификат Минцифры"; exit 3; }
# Набор для LiteLLM/Python: обычные корни + сертификат Минцифры (иначе остальные провайдеры не проверятся).
python3 -I -c 'import certifi,sys; sys.stdout.write(open(certifi.where()).read())' > "$d/bundle.pem" 2>/dev/null \
  || cat /etc/ssl/certs/ca-certificates.crt > "$d/bundle.pem"
cat "$d/root.pem" >> "$d/bundle.pem"

# 2. Токен. Ключ - в заголовок через файл (не в аргументы процесса).
printf 'Authorization: Basic %s\n' "$GIGACHAT_API_KEY" > "$d/hdr"
code=$(curl --silent --show-error --max-time 30 --retry 2 --cacert "$d/root.pem" -o "$d/resp.json" -w '%{http_code}'   -H "@$d/hdr" -H "RqUID: $(python3 -c 'import uuid;print(uuid.uuid4())')"   -H 'Content-Type: application/x-www-form-urlencoded' -H 'Accept: application/json'   --data 'scope=GIGACHAT_API_PERS' https://ngw.devices.sberbank.ru:9443/api/v2/oauth) || code=000
rm -f "$d/hdr"
if [ "$code" != 200 ]; then
  echo "::warning::OAuth GigaChat: HTTP $code, тело: $(head -c 300 "$d/resp.json" 2>/dev/null | tr -d '
')"   # тело отказа токена не содержит
  # форма ключа (не значение): длина, пробелы/переводы строк, приставка Basic, разбор base64 и двоеточие
  python3 -I -c 'import base64,os,sys
k=os.environ["GIGACHAT_API_KEY"]; r=k.strip()
try: dec=base64.b64decode(r.split()[-1],validate=True); ok=True; colon=b":" in dec
except Exception: ok=False; colon=False
print("::warning::форма GIGACHAT_API_KEY: len=%d ws_edges=%s inner_ws=%s basic_prefix=%s b64_ok=%s decoded_has_colon=%s"%(len(k),k!=r,any(c.isspace() for c in r),r.lower().startswith("basic"),ok,colon))'
  rm -f "$d/resp.json"; echo "::error::OAuth GigaChat не ответил (код 3: инфраструктура, не кандидат)"; exit 3
fi
tok=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["access_token"])' "$d/resp.json")   || { rm -f "$d/resp.json"; echo "::error::в ответе OAuth нет access_token"; exit 3; }
rm -f "$d/resp.json"
echo "::add-mask::$tok"
# Единый выход: файл (читают start_proxy.sh и run_aider.sh в том же шаге) и $GITHUB_ENV (следующие шаги)
{
  echo "GIGACHAT_ACCESS_TOKEN=$tok"
  echo "GIGACHAT_CA_BUNDLE=$d/bundle.pem"
} | tee "$d/env" >> "${GITHUB_ENV:-/dev/null}" >/dev/null
chmod 600 "$d/env"
echo "GigaChat: токен получен, набор сертификатов собран"
