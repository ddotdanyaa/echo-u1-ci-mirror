# Правила раннего отказа и сбоя трубы исполнителя gh-aw (ступень 1 ghaw-echo-worker.md); файл берётся с main при каждом запуске, правка без пересборки lock.
# Нужны: W, CARD_JSON, HINT_PATCH и функция fail шага.

# Карточка без готового теста отказывается ДО установки aider/litellm/mini-swe-agent (замер 06.12, 110 логов worker_failed: card:no_tests - 31 % запусков,
# ~5 мин машины на каждый). Тот же card2task.py и те же аргументы, что в вызове ниже по шагу, - решение совпадает.
early_no_tests() {
  printf '%s' "$CARD_JSON" > "$W/card.json"; printf '%s' "$HINT_PATCH" > "$W/hint.patch"
  if python3 -I "$W/card2task.py" --card "$W/card.json" --tree . --hint "$W/hint.patch" --task-test "$W/e_tt.txt" --task-code "$W/e_tc.txt" --meta "$W/e_meta.json" > "$W/e_out.txt" 2>&1      && [ "$(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1])).get("mode"))' "$W/e_meta.json")" = none ]; then
    cat "$W/e_out.txt"; echo "sig=card:no_tests"; fail "card:no_tests до установки aider"
  fi
}

# Сбой трубы, не вина карточки: модель ни разу не ответила (ни Aider, ни mini) или pytest не собрал/не нашёл тест (rc=4). Шаг падает без итога по Claim:
# gh-aw снимает попытку как worker_terminated (не worker_failed), и ghaw-submit-cards возвращает карточку (tries_infra не больше 3).
# Предметный отказ (красный тест, ворота) остаётся worker_failed: подача переводит такую карточку в триаж.
# Ошибки маршрута модели (07.12: 94 ответа 401 мёртвого ключа GigaChat сожгли попытки карточек как worker_failed): любой 401/403/429/5xx или тайм-аут
# в журнале LiteLLM-прокси при красной карточке - сбой трубы, не вина карточки. Возвратов не больше 3 на карточку (tries_infra в ghaw-submit-cards),
# потом infra_exhausted - петли нет. Проверка правила на журнале упавшего исполнителя: PIPE_ERR_RE ниже, grep -c по тексту журнала прогона.
PIPE_ERR_RE='AuthenticationError|PermissionDeniedError|RateLimitError|ServiceUnavailableError|InternalServerError|APITimeoutError|APIConnectionError|litellm\.Timeout|status_code[=: ]+(401|403|429|5[0-9][0-9])|401 Unauthorized|(401|403).{0,40}(Unauthorized|Forbidden|Invalid)'
infra_check() {
  [ "$rc" -eq 4 ] && fail "infra:collect rc=4"
  # Сбой трубы - только если модель НИ РАЗУ не ответила (ни Aider, ни mini): ответы считает прокси (строки «acompletion(model=...) 200 OK»
  # в его журнале - и Aider, и mini ходят через него) плюс «LLM RESPONSE» Aider. Прежнее правило «Aider упёрся в 600 с (arc=124) - сбой трубы»
  # метило предметные отказы как сбой трубы: пачка 07.12 16:16-17:39 UTC - E17.1, E43 (keep_green сломан, mini получал ответы) вернулись
  # как infra и шли по кругу до 3 раз по ~50 мин. Ответ модели был - отказ предметный и идёт по каскаду.
  local ne ok oa
  ne=$(cat "${T:-/tmp}/litellm.log" ${AH:-/tmp/aider}/llm.history ${AH:-/tmp/aider}/chat.history.md 2>/dev/null | grep -cE "$PIPE_ERR_RE")
  oa=$(grep -c '^LLM RESPONSE' ${AH:-/tmp/aider}/llm.history 2>/dev/null)
  if [ -n "${GHAW_SLOT:-}" ]; then
    # слот машины (пачка fac-183 или три попытки): прокси один на машину, его журнал - ответы ВСЕХ слотов. Прогон 48152491658 (08.12 20:23 UTC):
    # c1 и c2 без единого ответа модели (sig=mswea_skip:no_model_reply) списаны как card:tests_red_or_no_diff, потому что прокси отвечал слоту c3.
    # Ответы этого слота - только его Aider (llm.history) и его mini (api_calls в $W/ms_traj.json).
    ok=$(python3 -I -c 'import json,sys;print(((json.load(open(sys.argv[1])).get("info") or {}).get("model_stats") or {}).get("api_calls") or 0)' "$W/ms_traj.json" 2>/dev/null)
  else
    ok=$(grep -cE 'acompletion\(model=[^)]*\).{0,16}200 OK' "${T:-/tmp}/litellm.log" 2>/dev/null)
  fi
  ok=$(( ${ok:-0} + ${oa:-0} ))
  if [ "$ok" -eq 0 ]; then fail "infra:model_no_answer errors=${ne:-0} arc=${LAST_ARC:-0}"; fi
}

# Ключи моделей (07.12): в .github/litellm/config.yaml заведены места GIGACHAT_API_KEY_3 ... _12; развёртывание без секрета убирает готовый
# keys_filter.py до запуска прокси (иначе пустой ключ - 401 на каждом запросе). Новый ключ = только секрет в окружении agents.
# Файл берётся при source этого файла, пока FETCH_HEAD - main: card2task.py в early_no_tests делает git fetch factory-gates и сдвигает
# FETCH_HEAD (07.12 15:06 UTC, прогон 47849261890: «path '.github/litellm/keys_filter.py' does not exist in 'FETCH_HEAD'» -> infra:litellm_keys).
# Класс: всё, что шаг читает с main, читается в одном месте сразу после git fetch origin main, а не позже.
git show FETCH_HEAD:.github/litellm/keys_filter.py > "$W/keys_filter.py" 2>/dev/null || : > "$W/keys_filter.py"
llm_keys() {
  [ -s "$W/keys_filter.py" ] && "$T/vl/bin/python" -I "$W/keys_filter.py" "$W/litellm.yaml" || fail "infra:litellm_keys"
}
