# Шаг кода исполнителя gh-aw (ghaw-echo-worker.md, ступень 1): подключается через source; файл берётся с main при каждом запуске
# (как fast_tests.sh и test_imports.py) - правка шага без пересборки lock. Переменные шага: AOPT EXTRA TF RO CODE0 ATO W rc SECONDS.

# code_step: файлы правки - модули и пути из теста карточки и его помощников (test_imports.py), проход coder; тест красный - проход strong
code_step() { CODE=("${CODE0[@]}")
  mapfile -t TIMP < <(python3 -I "$W/test_imports.py" "${TF[@]}" 2>/dev/null)
  for f in "${TIMP[@]}"; do f=${f//[[:cntrl:]]/}; [ -n "$f" ] || continue; case " ${CODE[*]} " in *" $f "*) ;; *) CODE+=("$f");; esac; done
  echo "файлы правки: ${CODE[*]:-нет} (из импортов теста ${#TIMP[@]})"
  aider_code coder "$ATO" "$W/task_code.txt"
  # лестница моделей роутера (.github/litellm/config.yaml, «ступень сильнее»): тест красный после coder - один проход strong
  # (Gemini Flash -> Pro -> хвост) поверх правок, с текстом падения; квоты и отказы - штатные fallbacks/cooldown LiteLLM
  if [ $rc -ne 0 ] && [ $SECONDS -lt 1800 ]; then
    echo "шаг кода: тест красный после coder - ступень strong"
    { cat "$W/task_code.txt"; echo; echo "Прошлая попытка другой модели не сделала тест зелёным. Его падение сейчас:"
      grep -E '^E  |Error|assert|FAILED' "$W/after.txt" | head -20; echo "Правки прошлой попытки уже в файлах - исправь или замени их."; } > "$W/task_strong.txt"
    aider_code strong 600 "$W/task_strong.txt"
  fi
}

# aider_code <модель роутера> <секунды> <файл задания>: Aider с авто-тестом по тесту карточки, затем прогон теста (rc, after.txt)
aider_code() { local m=$1 t=$2 msg=$3 a ao=("${AOPT[@]/openai\/coder/openai\/$1}")
  aider_run() { timeout "$t" aider "${ao[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q ${TF[*]}" \
    --auto-lint --lint-cmd "python: ruff check --select F821,F822,F823" --message-file "$msg" "${RO[@]}" "${CODE[@]}" 2>&1 | tee "$W/aider_code.log"; return "${PIPESTATUS[0]}"; }
  aider_run; a=$?
  # 06.12: ответ GigaChat с вызовом функции роняет подсчёт истории Aider (json.dumps Function в summarize_start; E08.2, PORT-U94.5);
  # правки уже на диске - тот же вызов ещё раз с чистой историей
  if [ $a -ne 0 ] && grep -q "is not JSON serializable" "$W/aider_code.log"; then echo "aider: сбой истории (вызов функции в ответе модели) - повтор"; aider_run; a=$?; fi
  [ $a -eq 0 ] || echo "aider rc=$a ($m)"
  rm -rf .aider* 2>/dev/null; find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 15 "$W/after.txt"
}
