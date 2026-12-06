# Запасной исполнитель ступени 1 (стык «Исполнитель», план 00.8): готовый mini-swe-agent 2.4.6 (textbased) после того, как Aider
# (code_step: coder + strong) не сделал тест строки зелёным. Подключается через source; файл берётся с main при каждом запуске.
# Пробы: workflow mswea-probe (E68 зелёная, E41 зелёная при step_limit 150, GigaChat через тот же LiteLLM proxy и config.yaml).
# Переменные шага: T W TF CODE MODE rc SECONDS. Итог - rc и $W/after.txt, как у aider_code.
mswea_code() {
  [ -x "$T/vm/bin/mini" ] || { echo "mswea: mini не установлен - пропуск"; return 0; }
  local mt=$(( 3300 - SECONDS )); [ $mt -gt 2100 ] && mt=2100
  [ $mt -ge 300 ] || { echo "mswea: нет времени ($mt c) - пропуск"; return 0; }
  echo "mswea: Aider не сделал тест зелёным (rc=$rc) - запасной агент mini-swe-agent, срок $mt c"
  # код продукта - к базе (правки Aider красные); тесты, помощники и охранные тесты остаются
  git diff --name-only | grep -vE '^(tests/|conftest\.py)' | xargs -r git checkout -q --
  git ls-files --others --exclude-standard | grep -vE '^tests/' | xargs -r rm -f --
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" 2>&1 | tail -n 30 > "$W/ms_fail.txt"
  { echo "В репозитории $(pwd) (рабочая папка, все команды запускай из неё, cd не нужен) красный тест: python -m pytest -x -q ${TF[*]}"
    echo "Задача: правкой кода продукта (echo_sync/ и другие не-тестовые модули) исправь поведение, которое проверяет этот тест, так, чтобы он стал зелёным."
    echo "Правка должна исправлять причину падения по смыслу теста (прочти его докстринг), а не подгонять код под формальный признак теста."
    echo "Тесты, conftest.py и всё в tests/ не трогай и не создавай. Не запускай весь набор тестов, только этот тест. Резервных копий файлов (.bak) не создавай."
    echo; echo "Падение теста сейчас (последние 30 строк pytest -x -q):"; cat "$W/ms_fail.txt"
    echo; echo "Файлы-кандидаты (модули, которые импортирует тест и его помощники):"; printf '%s\n' "${CODE[@]}"
    echo; echo "Порядок работы: 1) воспроизведи падение одной командой python -m pytest -x -q ${TF[*]} из корня репозитория; 2) найди место в коде (grep -n, sed -n 'N,Mp', файлы читай по частям); 3) правь файл продукта; 4) перепроверь тем же тестом."
    echo "Когда тест зелёный, отправь итог командой: echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"; } > "$W/ms_task.txt"
  MSWEA_CONFIGURED=true MSWEA_COST_TRACKING=ignore_errors PAGER=cat timeout "$mt" "$T/vm/bin/mini" -c mini_textbased.yaml \
    -c agent.step_limit=150 -c agent.cost_limit=0 -c model.cost_tracking=ignore_errors -y --exit-immediately -o "$W/ms_traj.json" \
    --model-class litellm_textbased -m openai/coder -c model.model_kwargs.custom_llm_provider=openai \
    -c model.model_kwargs.api_base=http://127.0.0.1:4000/v1 -c model.model_kwargs.drop_params=true -c model.model_kwargs.timeout=300 \
    -t "$(cat "$W/ms_task.txt")" > "$W/ms.log" 2>&1; echo "mswea rc=$?"; tail -n 5 "$W/ms.log"
  python3 -I -c 'import json,sys;j=json.load(open(sys.argv[1]));i=j.get("info") or {};print("mswea: запросов",(i.get("model_stats") or {}).get("api_calls"),"итог",i.get("exit_status"))' "$W/ms_traj.json" 2>/dev/null || true
  # уборка: резервные копии агента, правки тестов
  git ls-files --others --exclude-standard | grep -E '\.(bak[0-9]*|orig|rej)$' | xargs -r rm -f --
  git diff --name-only | grep -E '^(tests/|conftest\.py)' | xargs -r git checkout -q --
  find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 15 "$W/after.txt"
}
