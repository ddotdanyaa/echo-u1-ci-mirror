# Запасной исполнитель ступени 1 (стык «Исполнитель», план 00.8): готовый mini-swe-agent 2.4.6 (textbased) после того, как Aider
# (code_step: coder + strong) не сделал тест строки зелёным. Подключается через source; файл берётся с main при каждом запуске.
# Пробы: workflow mswea-probe (E68 зелёная, E41 зелёная при step_limit 150, GigaChat через тот же LiteLLM proxy и config.yaml).
# Переменные шага: T W TF CODE MODE rc SECONDS. Итог - rc и $W/after.txt, как у aider_code.
# Защитный фильтр причины (владелец 06.12: «запускать мини только при падении теста»): mini зовётся только при предметном отказе Aider.
# Пропуск кончается своей строкой sig=mswea_skip:<причина>, rc остаётся красным, карточка завершится failed с видимой причиной.
#  1) Aider не получил ни одного ответа модели (в журнале нет ни одной строки «Tokens:»): квота, лимит, прокси, сеть, таймаут запроса;
#  2) тест карточки на базе (правки Aider откачены) не собирается или не запускается (pytest rc не 1: ImportError/SyntaxError при сборе, rc 2/4/5);
#  3) тест на базе зелёный (нечего чинить).
# Остаётся: тесты запустились и красные (assert/ожидание/вызов отсутствующего имени) - rc=1 pytest.
mswea_gate() {
  [ -f "$W/old_tests.lst" ] || : > "$W/old_tests.lst"
  if ! grep -qs 'Tokens:' "$W/aider_all.log"; then echo "sig=mswea_skip:no_model_reply (Aider не получил ни одного ответа модели: квота/прокси/сеть/таймаут запроса)"; return 1; fi
  # код продукта - к базе (правки Aider красные); тесты, помощники и охранные тесты остаются.
  # fac-205: ступень после ворот (MSWEA_KEEP_TREE=1) стартует от дерева coder - тест карточки у него зелёный, надо исправить регрессию, а не писать всё заново
  if [ -z "${MSWEA_KEEP_TREE:-}" ]; then
    git diff --name-only | grep -vE '^(tests/|conftest\.py)' | xargs -r git checkout -q --
    git ls-files --others --exclude-standard | grep -vE '^tests/' | xargs -r rm -f --
  fi
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/ms_full.txt" 2>&1; local prc=$?
  tail -n 30 "$W/ms_full.txt" > "$W/ms_fail.txt"
  if [ $prc -eq 0 ]; then echo "sig=mswea_skip:base_green (тест карточки на базе зелёный)"; return 1; fi
  if [ $prc -ne 1 ] || grep -qE 'errors? during collection|ERROR collecting' "$W/ms_full.txt"; then
    echo "sig=mswea_skip:test_not_runnable pytest_rc=$prc (сбор теста карточки: проблема контракта, не кода)"; tail -n 6 "$W/ms_full.txt"; return 1; fi
  return 0
}
mswea_code() {
  [ -x "$T/vm/bin/mini" ] || { echo "mswea: mini не установлен - пропуск"; return 0; }
  # Предел по замеру пачки 07.12 16:16-17:39 UTC (18 карточек): оба зелёных прогона mini - 28 вызовов модели (5,5 и 13 мин); 7 красных
  # дошли до 2100 с при 69-136 вызовах и не стали зелёными. 40 шагов = 28 x 1,4 запаса; 900 с держит и 13-минутный успех (8 мин его обрезали бы).
  local mt=$(( 3300 - SECONDS )); [ $mt -gt 900 ] && mt=900
  [ $mt -ge 300 ] || { echo "mswea: нет времени ($mt c) - пропуск"; return 0; }
  mswea_gate || { declare -F stage_mark >/dev/null && stage_mark mini skip; return 0; }   # fac-197
  echo "mswea: Aider не сделал тест зелёным (rc=$rc), тест красный по существу - запасной агент mini-swe-agent, срок $mt c"
  { echo "В репозитории $(pwd) (рабочая папка, все команды запускай из неё, cd не нужен) красный тест: python -m pytest -x -q ${TF[*]}"
    echo "Задача: правкой кода продукта только в echo_sync/ и tools/ (новый модуль - тоже туда; файлы в корне репозитория и в других папках ворота отклонят) исправь поведение, которое проверяет этот тест, так, чтобы он стал зелёным."
    [ -n "${MSWEA_KEEP_TREE:-}" ] && echo "В рабочем дереве уже лежит правка прошлой ступени: тест карточки с ней зелёный, но она ломает другие тесты из списка. Не откатывай её целиком: исправь поломку (git diff покажет правку), тест карточки должен остаться зелёным."
    echo "Правка должна исправлять причину падения по смыслу теста (прочти его докстринг), а не подгонять код под формальный признак теста."
    echo "Тесты, conftest.py и всё в tests/ не трогай и не создавай. Не запускай весь набор тестов, только этот тест. Резервных копий файлов (.bak) не создавай."
    echo; echo "Падение теста сейчас (последние 30 строк pytest -x -q):"; cat "$W/ms_fail.txt"
    echo; echo "Файлы-кандидаты (модули, которые импортирует тест и его помощники):"; printf '%s\n' "${CODE[@]}"
    echo; echo "Порядок работы: 1) воспроизведи падение одной командой python -m pytest -x -q ${TF[*]} из корня репозитория; 2) найди место в коде (grep -n, sed -n 'N,Mp', файлы читай по частям); 3) правь файл продукта; 4) перепроверь тем же тестом."
    echo "Когда тест зелёный, отправь итог командой: echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"; } > "$W/ms_task.txt"
  # повторы и ожидание окон rpm/остывание ключей - дело прокси LiteLLM; клиент делает только 3 подряд повтора (fac-193)
  MSWEA_MODEL_RETRY_STOP_AFTER_ATTEMPT=12 MSWEA_CONFIGURED=true MSWEA_COST_TRACKING=ignore_errors PAGER=cat timeout "$mt" "$T/vm/bin/mini" -c mini_textbased.yaml \
    -c agent.step_limit=40 -c agent.cost_limit=0 -c model.cost_tracking=ignore_errors -y --exit-immediately -o "$W/ms_traj.json" \
    --model-class litellm_textbased -m openai/coder -c model.model_kwargs.custom_llm_provider=openai \
    -c model.model_kwargs.api_base=http://127.0.0.1:4000/v1 -c model.model_kwargs.drop_params=true -c model.model_kwargs.timeout=300 \
    -t "$(cat "$W/ms_task.txt")" > "$W/ms.log" 2>&1; echo "mswea rc=$?"; tail -n 5 "$W/ms.log"
  python3 -I -c 'import json,sys;j=json.load(open(sys.argv[1]));i=j.get("info") or {};print("mswea: запросов",(i.get("model_stats") or {}).get("api_calls"),"итог",i.get("exit_status"))' "$W/ms_traj.json" 2>/dev/null || true
  # уборка: резервные копии агента, правки тестов
  git ls-files --others --exclude-standard | grep -E '\.(bak[0-9]*|orig|rej)$' | xargs -r rm -f --
  git diff --name-only | grep -E '^(tests/|conftest\.py)' | grep -vxFf "$W/old_tests.lst" | xargs -r git checkout -q --   # старые тесты карточки (old_tests) правит Aider - не откатывать
  find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 15 "$W/after.txt"
  declare -F stage_mark >/dev/null && stage_mark mini "$([ $rc -eq 0 ] && echo green || echo red)"   # fac-197
}

# Ступень после проваленных ворот (вызов из шага 1 исполнителя): Aider сделал тест карточки зелёным, но правка ломает сбор, быстрые
# соседние тесты или keep_green - предметный отказ, следующая ступень каскада mini-swe-agent от базы: тест карточки и сломанные
# соседи зелёные. 07.12, пачка 20: первые 4 провала - breaks_* после зелёного теста карточки, mini не звался (ждал только красный тест).
# fac-205 (круг 4, ROW-U94.6.v9: 2856 id в задании mini, LimitsExceeded): в задание идёт не больше 30 id сломанных тестов
mswea_cap_ids() { [ "$(wc -l < "$1")" -gt 30 ] && { head -n 30 "$1" > "$1.cap"; mv "$1.cap" "$1"; }; return 0; }
mswea_after_gates() {
  { [ -s "$W/new.ids" ] && cat "$W/new.ids"
    python3 -I -c 'import json,sys;v=json.load(open(sys.argv[1])).get("keep_green") or [];print(chr(10).join(v if isinstance(v,list) else [v]))' "$W/meta.json" 2>/dev/null
    # только НОВЫЕ ошибки сбора: файлы, которые не собираются и на базе (col0.txt; без него - все считаются базовыми), в список не идут.
    # 08.12, разбор 123 ночных провалов: в 55 тест карточки был зелёным, правку отбили ворота, а mini не запускался - сюда попадал
    # базовый tests/test_c24_ext_why.py (FileNotFoundError при сборе на claude/one), и mswea_gate видел «тест не запускается»
    grep -E '^ERROR [^ :]+\.py' "$W/col1.txt" 2>/dev/null | awk '{print $2}' | sed 's/::.*//' | grep -vxFf <(grep -E '^ERROR [^ :]+\.py' "$W/col0.txt" 2>/dev/null | awk '{print $2}' | sed 's/::.*//' | grep . || echo '^$') | { [ -s "$W/col0.txt" ] && cat || :; }; } | sed 's/\[.*$//' | grep . | LC_ALL=C sort -u | head -n 40 > "$W/broken.ids"   # без параметров: в id бывают пробелы
  echo "ворота: сломано $(grep -c . "$W/broken.ids") тестов - ступень mini-swe-agent (от дерева coder, в задании не больше 30 id)"
  mswea_cap_ids "$W/broken.ids"; export MSWEA_KEEP_TREE=1
  local TF0=("${TF[@]}") BR; mapfile -t BR < "$W/broken.ids"; mapfile -t TF < <(printf '%s\n' "${TF0[@]}" "${BR[@]}" | grep . | awk '!s[$0]++')
  mswea_code; unset MSWEA_KEEP_TREE
  TF=("${TF0[@]}")
  [ $rc -eq 0 ] || return 0
  col_run "$W/col1.txt"; E1=$(grep -cE '^ERROR [^ :]+\.py' "$W/col1.txt"); [ "$E1" -gt "${E0:-0}" ] && { echo "card:breaks_collection_after_mswea"; rc=9; }
  [ $rc -eq 0 ] && fast_check
  [ $rc -eq 0 ] && keep_green_check
  return 0
}
