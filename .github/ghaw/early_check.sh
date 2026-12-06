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

# Сбой трубы, не вина карточки: Aider упёрся в предел времени (rc=124: 429/квоты) или pytest не собрал/не нашёл тест (rc=4). Шаг падает без итога по Claim:
# gh-aw снимает попытку как worker_terminated (не worker_failed), и ghaw-submit-cards возвращает карточку (tries_infra не больше 3).
# Предметный отказ (красный тест, ворота) остаётся worker_failed: подача переводит такую карточку в триаж.
infra_check() {
  if [ "${LAST_ARC:-0}" -eq 124 ] || [ "$rc" -eq 4 ]; then fail "infra:aider_timeout_or_collect rc=$rc arc=${LAST_ARC:-0}"; fi
}
