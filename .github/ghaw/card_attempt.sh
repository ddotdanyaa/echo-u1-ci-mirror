# Шаг кода и ворота карточки исполнителя gh-aw (ghaw-echo-worker.md, ступень 1): подключается через source, файл берётся с main при каждом
# запуске (правка без пересборки lock). Здесь: card_attempt - одна попытка карточки (код -> mswea -> ворота -> коммит; перенос из md без смены логики),
# card_main - эскалация best-of-3 (k=3 независимые попытки той же карточки параллельно в git worktree; компас владельца П9: k независимых быстрых моделей ->
# детерминированный проверяющий). Победитель - первый слот с rc=0 после всех ворот и коммитом; остальные снимаются сразу.
# Ждёт от шага: T W CARD_JSON MODE TEST_PATH TF CODE ID STATUS S0_MODE; функции jg fail, готовые aider_step.sh/fast_tests.sh/mswea_step.sh/early_check.sh.

# fac-188: настройки моделей Aider (system_prompt_prefix против разметки вызова инструмента у GigaChat-4) - штатный --model-settings-file.
# Файл берётся с main здесь, при source в шаге (cwd - checkout с FETCH_HEAD); в worktree слотов FETCH_HEAD свой, поэтому путь общий в /tmp.
AMS=/tmp/ghaw-aider.model.settings.yml; git show FETCH_HEAD:.github/ghaw/aider.model.settings.yml > "$AMS" 2>/dev/null || rm -f "$AMS"

# тяжёлые прогоны pytest разных слотов идут по очереди (4 ядра, 16 ГБ на машину): обёртка берёт flock /tmp/pytest.lock на время вызова функции
wrap_locks() { local f; for f in "$@"; do eval "_orig_$(declare -f "$f")"
  eval "$f() { local _fd; exec {_fd}>/tmp/pytest.lock; flock \$_fd; _orig_$f \"\$@\"; local _r=\$?; exec {_fd}>&-; return \$_r; }"; done; }

# fac-197: разметка исхода по ступеням (port / coder / strong / mini): строка «ступень исход» в $W/stages; исходы green | red | timeout | skip | merge.
# Читают card_finish (строка ghaw-status stages в журнале и улике) и batch_results (results.json: stages, won_by): по ним решают, где теряется выход (П8).
stage_mark() {
  echo "$1 $2" >> "${W:-/tmp}/stages"
}

# снять все процессы слота: подоболочка слота и любой потомок с GHAW_SLOT=N в окружении (timeout уводит aider в свою группу процессов - kill группы не берёт)
kill_slot() { local S=$1 p e
  [ -n "${SLOT_PID[$S]:-}" ] && kill -KILL "${SLOT_PID[$S]}" 2>/dev/null
  for e in /proc/[0-9]*/environ; do p=${e#/proc/}; p=${p%/environ}
    [ "$p" = "$$" ] && continue
    tr '\0' '\n' < "$e" 2>/dev/null | grep -qx "GHAW_SLOT=$S" && kill -KILL "$p" 2>/dev/null
  done; return 0; }

# улика карточки: /tmp/ev/<card_id>.txt (свой слот карточки + слоты k=3, если были); артефакт грузит шаг workflow, имя - batch_results
write_ev() { mkdir -p /tmp/ev; local S Wn f out=/tmp/ev/$ID.txt
  ev_dir() { local Wd=$1 desc=$2
    echo; echo "=== $desc status=$(cat "$Wd/status" 2>/dev/null || echo none) ==="
    grep -hE 'sig=|card:|port:|ghaw-status' "$Wd/slot.log" 2>/dev/null | head -n 20
    echo "--- тест карточки, хвост падения (до 60 строк)"; { [ -s "$Wd/after.txt" ] && tail -n 60 "$Wd/after.txt" || tail -n 60 "$Wd/base.txt"; } 2>/dev/null
    echo "--- mini-swe-agent, 40 строк"; tail -n 40 "$Wd/ms.log" 2>/dev/null | cut -c1-300; }
  { echo "card=$ID mode=${MODE:-} s0_mode=${S0_MODE:-} status=${STATUS:-} tests=${TF[*]:-}"
    ev_dir "$W" "карточка"
    echo "--- история Aider карточки, 40 строк"; tail -n 40 "${AH:-/tmp/aider}/chat.history.md" 2>/dev/null | grep -vE '^(<<<<<<<|=======|>>>>>>>)' | cut -c1-300
    for S in 1 2 3; do Wn=/tmp/ghaw-w$S; [ -d "$Wn" ] || continue
      ev_dir "$Wn" "slot $S (${SLOT_DESC[$S]:-})"
      echo "--- история Aider слота, 40 строк"; tail -n 40 "/tmp/aider$S/chat.history.md" 2>/dev/null | grep -vE '^(<<<<<<<|=======|>>>>>>>)' | cut -c1-300
    done; } > "$out"
  echo "улика: $out ($(wc -l < "$out") строк)"; }

# card_main: эскалация best-of-3 (fac-183: теперь только пачка из одной карточки с полем attempts=3): одна попытка (карточка без готового теста,
# тест уже зелёный, режим не patch) или k=3 независимые попытки той же карточки параллельно
card_main() {
  if [ -n "${STATUS:-}" ] || [ "$MODE" != patch ] || [ ${#TF[@]} -eq 0 ] || [ -n "${GHAW_SINGLE:-}" ]; then SLOT=0 AH=${AH:-/tmp/aider} BRN=ghaw/$ID card_attempt; return; fi
  timeout 600 python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/pre.txt" 2>&1; local prc=$?
  [ $prc -ne 0 ] || { echo "pre: тест карточки зелёный на базе - одна попытка (already_done)"; SLOT=0 AH=${AH:-/tmp/aider} BRN=ghaw/$ID card_attempt; return; }
  python3 -m pip install -q --disable-pip-version-check vulture > /dev/null 2>&1   # один раз до слотов: общий venv
  local S Wn BASE MAIN; MAIN=$(pwd); BASE=$(git rev-parse HEAD); declare -gA SLOT_PID SLOT_DESC
  SLOT_DESC=([1]="Aider coder -> strong -> mini" [2]="mini-swe-agent сразу" [3]="Aider coder udiff")
  for S in 1 2 3; do Wn=/tmp/ghaw-w$S; mkdir -p "$Wn"; cp -p "$W"/* "$Wn"/ 2>/dev/null; rm -f "$Wn/status"
    git worktree add -q --detach "/tmp/wt_$S" "$BASE" || { echo "slot$S: worktree не создан"; echo "failed" > "$Wn/status"; continue; }
    git ls-files -m -o --exclude-standard -z | xargs -0 -r cp --parents -t "/tmp/wt_$S"   # наложенные подсказкой тесты и файлы verify
    ( cd "/tmp/wt_$S" && export GHAW_SLOT=$S && SLOT=$S && W=$Wn && AH=/tmp/aider$S && BRN=ghaw/$ID-s$S && mkdir -p "$AH" && set +e
      fail() { echo "::warning::$1"; case "$1" in infra:*) echo "sig=$1"; echo "$1" > "$W/status"; exit 1;; esac; echo failed > "$W/status"; exit 0; }
      { card_attempt; echo "$BRN" > "$W/branch"; echo "${STATUS:-failed}" > "$W/status"; } 2>&1 | sed -u "s/^/[s$S] /" | tee "$W/slot.log" ) &
    SLOT_PID[$S]=$!; echo "slot$S запущен (pid ${SLOT_PID[$S]}): ${SLOT_DESC[$S]}"
  done
  local WIN= alive st
  while :; do alive=0
    for S in 1 2 3; do Wn=/tmp/ghaw-w$S
      if [ -f "$Wn/status" ]; then [ "$(cat "$Wn/status")" = ready ] && [ -z "$WIN" ] && WIN=$S
      elif kill -0 "${SLOT_PID[$S]:-0}" 2>/dev/null; then alive=1
      else sleep 2; [ -f "$Wn/status" ] || { echo "no_status" > "$Wn/status"; echo "slot$S: подоболочка кончилась без итога"; }; fi
    done
    [ -n "$WIN" ] && break; [ $alive -eq 0 ] && break; sleep 5
  done
  for S in 1 2 3; do [ "$S" = "$WIN" ] && continue; kill_slot "$S"; [ -f "/tmp/ghaw-w$S/status" ] || echo "killed_loser" > "/tmp/ghaw-w$S/status"; done
  for S in 1 2 3; do echo "ghaw-status slot$S $(cat "/tmp/ghaw-w$S/status" 2>/dev/null)" | tee -a "$GITHUB_STEP_SUMMARY"; done
  if [ -n "$WIN" ]; then
    echo "победитель: слот $WIN (${SLOT_DESC[$WIN]}), ветка $(cat "/tmp/ghaw-w$WIN/branch")"
    git reset -q --hard; git clean -fdq; git checkout -q -B "ghaw/$ID" "$(cat "/tmp/ghaw-w$WIN/branch")" && { STATUS=ready; rc=0; echo "ghaw-status winner slot=$WIN" | tee -a "$GITHUB_STEP_SUMMARY"; return 0; }
    echo "sig=card:winner_checkout_failed"; STATUS=failed; return 0
  fi
  local ninfra=0; for S in 1 2 3; do case "$(cat "/tmp/ghaw-w$S/status" 2>/dev/null)" in infra:*) ninfra=$((ninfra+1));; esac; done
  [ $ninfra -eq 3 ] && fail "infra:all_slots_no_answer"
  STATUS=failed; echo "sig=card:no_slot_won infra_slots=$ninfra"; return 0
}

# fac-205 (круг 4, ROW-U129.v9: «1 passed, 1 error», RuntimeError в teardown фикстуры): тест красный на базе не по assert, а по ошибке setup/teardown
# при прошедшем теле - правкой кода продукта это не лечится, три ступени уходят впустую. Отказ сразу, без модели.
bad_test_base() { grep -qE 'ERROR at (setup|teardown) of' "$1" && ! grep -qE '^FAILED ' "$1" && grep -qE '[0-9]+ passed' "$1"; }

card_attempt() {
AH=${AH:-/tmp/aider}; BRN=${BRN:-ghaw/$ID}; mkdir -p "$AH"
AOPT=(--model openai/coder --weak-model openai/fast --edit-format diff --no-show-model-warnings --yes-always --no-auto-commits --no-show-release-notes
      --no-dirty-commits --no-gitignore --no-analytics --no-check-update --no-stream --no-pretty --no-suggest-shell-commands --no-detect-urls --timeout 300
      --max-chat-history-tokens 128000 --input-history-file $AH/input.history --chat-history-file $AH/chat.history.md --llm-history-file $AH/llm.history)
[ -s "${AMS:-}" ] && AOPT+=(--model-settings-file "$AMS")
# режим card: теста ещё нет - Aider пишет его по testStrategy (штатный вызов, без авто-проверки).
# Файл теста новый и короткий - штатный формат Aider whole (файл целиком): замер 06.12, 7 из 16 неудач - card:no_test_written,
# модель не смогла собрать блок SEARCH/REPLACE для пустого файла (aider edit-errors). Последний --edit-format важнее AOPT.
if [ "$MODE" = card ]; then
  # код, который называет карточка, - только для чтения (живой журнал 06.12: модель вместо теста просила «добавьте файлы в чат»)
  RC=(); for f in "${CODE[@]}"; do [ -f "$f" ] && RC+=(--read "$f"); done; echo "код карточки для теста: ${#RC[@]} опций чтения"
  timeout 900 aider "${AOPT[@]}" --edit-format whole --no-auto-test --map-tokens 2048 --message-file "$W/task_test.txt" "${RC[@]}" "$TEST_PATH" || true
  [ -s "$TEST_PATH" ] || { echo "card:no_test_written"; echo "status=failed" >> "$GITHUB_OUTPUT"; STATUS=failed; }
fi
# Aider при записи теста мог заодно написать код: оставляем только файл теста, иначе база «зелёная» и карточка ложно already_done
if [ "$MODE" = card ] && [ -s "$TEST_PATH" ]; then cp "$TEST_PATH" "$W/t.py"; git checkout -q -- .; git clean -fdq; mkdir -p "$(dirname "$TEST_PATH")"; cp "$W/t.py" "$TEST_PATH"; fi
# тест карточки должен звать код проекта (импорт пакета/модуля корня или помощника tests/*.py, который сам зовёт echo_sync):
# аудит 06.12 - зелёный на базе тест с собственной реализацией закрывал карточку already_done без PR (готовый ast из stdlib)
uses_project() { python3 -I - "$1" <<'PY'
import ast, os, sys
try: tree = ast.parse(open(sys.argv[1], encoding="utf8").read())
except Exception: sys.exit(1)
mods = set()
for n in ast.walk(tree):
    if isinstance(n, ast.Import): mods |= {x.name.split(".")[0] for x in n.names}
    elif isinstance(n, ast.ImportFrom) and n.module and not n.level: mods.add(n.module.split(".")[0])
def proj(m):
    if m in ("tests", "conftest"): return False
    if os.path.isdir(m) or os.path.isfile(m + ".py"): return True
    p = os.path.join("tests", m + ".py")
    return os.path.isfile(p) and "echo_sync" in open(p, encoding="utf8", errors="replace").read()
sys.exit(0 if any(proj(m) for m in mods) else 1)
PY
}
STATUS=${STATUS:-}
if [ -z "$STATUS" ]; then
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/base.txt" 2>&1; rc=$?; tail -n 15 "$W/base.txt"
  if [ "$MODE" = card ] && [ $rc -eq 0 ] && ! uses_project "$TEST_PATH"; then
    echo "card:test_without_project_code"
    echo "Тест $TEST_PATH зелёный ещё до правки кода и не вызывает код проекта - он проверяет сам себя. Перепиши его: импортируй настоящий код проекта (пакет echo_sync или помощники tests/helpers_*.py, видные в чате), не объявляй в тесте проверяемые функции и классы. До правки кода тест должен быть красным. Ответ - файл теста целиком." > "$W/fixtest.txt"
    RC=(); for f in "${CODE[@]}"; do [ -f "$f" ] && RC+=(--read "$f"); done
    timeout 600 aider "${AOPT[@]}" --edit-format whole --no-auto-test --map-tokens 2048 --message-file "$W/fixtest.txt" "${RC[@]}" "$TEST_PATH" || true
    cp "$TEST_PATH" "$W/t.py"; git checkout -q -- .; git clean -fdq; mkdir -p "$(dirname "$TEST_PATH")"; cp "$W/t.py" "$TEST_PATH"
    python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/base.txt" 2>&1; rc=$?; tail -n 15 "$W/base.txt"
    uses_project "$TEST_PATH" || { echo "card:test_without_project_code_after_fix"; STATUS=failed; }
  fi
  if [ "$STATUS" != failed ] && [ $rc -ne 0 ] && bad_test_base "$W/base.txt"; then echo "card:bad_test teardown_or_setup_error_on_base"; echo "sig=card:bad_test"; STATUS=failed; fi
  if [ "$STATUS" = failed ]; then :
  elif [ $rc -eq 0 ] && ! grep -qiE 'skipped|xfail|xpass' "$W/base.txt"; then STATUS=already_done
    # стык 2: тест строки из verify (factory-gates) зелёный на базе - в PR уходит сам охранный тест с китом (строка закрывается коммитом с тестом)
    mapfile -t NEWT < <(git ls-files --others --exclude-standard -- tests/verify)
    if [ ${#NEWT[@]} -gt 0 ]; then
      echo "охранный тест в PR: ${NEWT[*]}"
      git checkout -q -b "$BRN" && git add -- "${NEWT[@]}" && git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "$ID: охранный тест строки" && STATUS=ready || STATUS=failed
    fi
  else
    EXTRA=(--map-tokens 0); [ ${#CODE[@]} -eq 0 ] && EXTRA=(--map-tokens 2048)
    RO=(); for f in "${TF[@]}"; do RO+=(--read "$f"); done
    # кит охранного теста verify (помощники рядом с тестом) - тоже только чтение: 06.12 12:40 ROW-E36.v1 файлов правки не было,
    # и модель правила tests/verify/question/question_kit.py вместо кода продукта
    while IFS= read -r f; do [ -n "$f" ] && RO+=(--read "$f"); done < <(printf '%s\n' "${TF[@]}" | grep '^tests/verify/' | xargs -r -n1 dirname | sort -u | while IFS= read -r d; do find "$d" -maxdepth 1 -name '*.py' ! -name 'test_*' ! -name 'conftest.py' | sort; done)
    # шаг кода: файлы правки - модули и пути из теста карточки (06.12: шаг кода просил «добавьте echo_sync/journal.py»)
    CODE0=("${CODE[@]}"); ATO=1200
    source "$W/aider_step.sh"   # code_step и aider_code - .github/ghaw/aider_step.sh на main (правка без пересборки lock)
    [ "${S0_MODE:-}" = patch_merge ] && [ "$MODE" = patch ] && patch_merge_prepare; old_tests_prepare   # old_tests карточки - Aider на правку; ступень 0 не наложила патч: перенос готового diff Aider-ом (aider_step.sh)
    # база сравнения - по требованию, через git stash (06.12: базовый прогон до Aider брал 2,7 из 6,5 мин шага)
    # база сравнения - по требованию: git worktree базы (fast_start), без базы - git stash под flock (stash общий для всех worktree репозитория)
    on_base() { if [ -d "$W/base/tests" ]; then ( cd "$W/base" && "$@" ); return; fi
      if [ -z "$(git status --porcelain)" ]; then "$@"; return; fi
      ( flock 8; git stash push -q -u || { echo "card:stash_failed"; exit 1; }; "$@"; git stash pop -q || echo "card:stash_pop_failed" ) 8>/tmp/stash.lock; }
    col_run() { python -m pytest --collect-only -q -p no:cacheprovider tests > "$1" 2>&1; }
    # быстрые тесты проекта (< 1 с): база фоном, пока Aider ждёт модель; логика - .github/ghaw/fast_tests.sh на main
    source "$W/fast_tests.sh"; wrap_locks fast_run col_run keep_green_check; fast_start
    case "${SLOT:-0}" in
      2) # попытка 2: mini-swe-agent сразу от базы, без Aider (mswea_gate требует «Tokens:» в журнале Aider - здесь Aider не зовётся)
         echo "slot2: mini-swe-agent сразу, без Aider"; echo "Tokens: slot2 без Aider" > "$W/aider_all.log"
         mapfile -t TIMP < <(python3 -I "$W/test_imports.py" "${TF[@]}" 2>/dev/null); CODE=("${CODE0[@]}")
         for f in "${TIMP[@]}"; do f=${f//[[:cntrl:]]/}; [ -n "$f" ] || continue; case " ${CODE[*]} " in *" $f "*) ;; *) CODE+=("$f");; esac; done ;;
      3) # попытка 3: Aider на coder (GigaChat order 1; группа giga на тех же ключах убрана 09.12), другой формат правки и карта репозитория
         NO_MSWEA=1; FIRST_MODEL=coder; EXTRA=(--map-tokens 1024)
         for i in "${!AOPT[@]}"; do [ "${AOPT[i]}" = diff ] && AOPT[i]=udiff; done
         echo "slot3: Aider coder, edit-format udiff, map-tokens 1024"; code_step ;;
      *) code_step ;;
    esac
    # запасной исполнитель: только режим patch и только когда Aider (coder + strong) не довёл тест до зелёного; дальше прежняя цепочка
    if [ $rc -ne 0 ] && [ "$MODE" = patch ] && [ -z "${NO_MSWEA:-}" ]; then source "$W/mswea_step.sh"; mswea_code; fi
    # тест карточки невыполним правкой кода (разбор 06.12 04:33: 5 из 6 провалов) или ответ модели не в формате правки - второй вариант
    # теста с текстом падения и снова шаг кода (план 00.8: k > 1 по названной причине; срок задания 30 мин - по остатку времени шага)
    if [ $rc -ne 0 ] && [ "$MODE" = card ] && [ $SECONDS -lt 900 ]; then
      echo "card:retry_test rc=$rc за $SECONDS c"
      { cat "$W/task_test.txt"; echo; echo "Прошлый вариант этого теста не удалось сделать зелёным правкой кода проекта. Его падение:"; grep -E '^E  |Error|assert' "$W/after.txt" | head -12
        echo "Ответ модели, правившей код:"; tail -n 20 $AH/chat.history.md | grep -vE '^(<<<<<<<|=======|>>>>>>>)' | cut -c1-300; echo "Напиши тест заново по тем же правилам, без этой ошибки."; } > "$W/task_test2.txt"
      cp "$TEST_PATH" "$W/t_old.py" 2>/dev/null; git checkout -q -- .; git clean -fdq; mkdir -p "$(dirname "$TEST_PATH")"
      timeout 600 aider "${AOPT[@]}" --edit-format whole --no-auto-test --map-tokens 2048 --message-file "$W/task_test2.txt" "${RC[@]}" --read "$W/t_old.py" "$TEST_PATH" || true
      [ -s "$TEST_PATH" ] && { cp "$TEST_PATH" "$W/t.py"; git checkout -q -- .; git clean -fdq; mkdir -p "$(dirname "$TEST_PATH")"; cp "$W/t.py" "$TEST_PATH"; }
      timeout 180 python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/base.txt" 2>&1; rc=$?; tail -n 8 "$W/base.txt"; ATO=$(( 1300 - SECONDS )); [ $ATO -gt 600 ] && ATO=600
      if [ -s "$TEST_PATH" ] && [ $rc -ne 0 ] && [ $ATO -gt 180 ] && uses_project "$TEST_PATH"; then code_step; else echo "card:retry_test_unusable rc=$rc ATO=$ATO"; rc=8; fi
    fi
    RC_CARD=$rc
    # правка не должна ломать сбор чужих тестов (05.12: ImportError при сборе - пачка Trunk красная в 17 частях)
    if [ $rc -eq 0 ]; then
      col_run "$W/col1.txt"; E1=$(grep -cE '^ERROR [^ :]+\.py' "$W/col1.txt")
      E0=0; if [ "$E1" -gt 0 ]; then on_base col_run "$W/col0.txt"; E0=$(grep -cE '^ERROR [^ :]+\.py' "$W/col0.txt" 2>/dev/null); E0=${E0:-0}; fi
      if [ "$E1" -gt "$E0" ]; then
        echo "card:breaks_collection $E0 -> $E1"
        { echo "Твоя правка ломает сбор других тестов (ошибок сбора было $E0, стало $E1):"; grep -E '^ERROR [^ :]+\.py' "$W/col1.txt" | head -20
          echo "Исправь код так, чтобы эти тесты снова собирались, а тест карточки остался зелёным. Тесты и conftest.py не меняй."; } > "$W/fixcol.txt"
        mapfile -t ED < <(git diff --name-only | grep -v '^tests/')
        timeout 600 aider "${AOPT[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q ${TF[*]}" --message-file "$W/fixcol.txt" "${RO[@]}" "${CODE[@]}" "${ED[@]}" || echo "aider rc=$?"
        rm -rf .aider* 2>/dev/null
        python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 5 "$W/after.txt"
        col_run "$W/col1.txt"; E1=$(grep -cE '^ERROR [^ :]+\.py' "$W/col1.txt")
        [ "$E1" -gt "$E0" ] && { echo "card:breaks_collection_after_fix $E0 -> $E1"; rc=9; }
      fi
    fi
    # правка не должна ломать быстрые тесты проекта (8 из 34 PR выкинуты Trunk за тесты, замер 06.12 07:00 UTC)
    [ $rc -eq 0 ] && fast_check
    [ $rc -eq 0 ] && keep_green_check   # keep_green: соседние тесты прошлой попытки остаются зелёными (aider_step.sh)
    [ $RC_CARD -eq 0 ] && [ $rc -ne 0 ] && [ "$MODE" = patch ] && [ -z "${NO_MSWEA:-}" ] && { source "$W/mswea_step.sh"; mswea_after_gates; }   # ворота не пройдены - ступень mini
    # ворота - последним шагом перед коммитом: круги исправления (fast_check, keep_green_check, stub_check, ступень mini) зовут модель уже после
    # ворот, а Aider с --yes сам добавляет в чат файл «только для чтения» и правит его (08.12 ROW-U252.v1, PR 789: тест карточки ослаблен
    # 3000 -> 22000 мс в круге fast_check после «ворота правки: пройдены»). diff_gate_check возвращает файлы verify из factory-gates и гонит тест заново.
    [ $rc -eq 0 ] && { stub_check && diff_gate_check; }
    # файлы вне allowed-files (safe-outputs отклоняет весь PR: аудит 06.12 - 3 из 9 готовых правок потеряны) - вернуть до коммита;
    # маски те же, что в safe-outputs.create-pull-request.allowed-files выше
    if [ $rc -eq 0 ]; then
      OUT=(); while IFS= read -r f; do [ -n "$f" ] || continue; in_allowed "$f" || OUT+=("$f"); done < <(git status --porcelain -uall | cut -c4- | sed -E 's/.* -> //')
      if [ ${#OUT[@]} -gt 0 ]; then
        echo "card:outside_allowed ${OUT[*]}"
        for f in "${OUT[@]}"; do git checkout -q -- "$f" 2>/dev/null || rm -f -- "$f"; done
        python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 5 "$W/after.txt"
        [ $rc -eq 0 ] || echo "card:needs_files_outside_allowed"
      fi
    fi
    if [ $rc -eq 0 ] && [ -n "$(git status --porcelain)" ]; then
      find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null; find . -name "*.pyc" -delete 2>/dev/null
      # в коммит - только маски allowed-files (06.12: .pyc и «None» от прогонов - 16 из 16 правок отклонены safe-outputs)
      git checkout -q -b "$BRN" && git add -A
      DROP=(); while IFS= read -r f; do [ -n "$f" ] || continue; in_allowed "$f" || DROP+=("$f"); done < <(git diff --cached --name-only)
      [ ${#DROP[@]} -gt 0 ] && { echo "card:dropped_from_commit ${DROP[*]}"; git reset -q -- "${DROP[@]}"; }
      if git diff --cached --quiet; then STATUS=failed; echo "sig=card:only_files_outside_allowed"
      else git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "$ID: aider" && STATUS=ready || STATUS=failed; fi
      git checkout -q -- . 2>/dev/null; git clean -fdq 2>/dev/null
    else
      infra_check
      STATUS=failed; echo "sig=card:tests_red_or_no_diff rc=$rc"
    fi
  fi
fi
}

# ===== Пачка (fac-183, владелец 08.12 13:10: «на 3 ядрах разные задачи»): до K РАЗНЫХ карточек на одной машине, по ядру на карточку =====
# Заявка gh-aw одна на прогон (Claim), поэтому пачка - один Work с payload {"bundle": [...]}; прежняя нагрузка из одной карточки = пачка из одной.
# Шаг workflow кладёт карточки в $BUNDLE/<i>/ (card.json id title order old_tests.lst hint.patch), n и attempts - в $BUNDLE/n, $BUNDLE/attempts.
# Каждая карточка - свой git worktree от базы claude/one, своя ветка ghaw/<id>, свои W=/tmp/ghaw-c<i> и Aider AH=/tmp/aider-c<i>; общие на машину:
# pip-кэш, venv (vl/va/vm), один прокси LiteLLM :4000, pytest под flock /tmp/pytest.lock. Кэшей pytest нет (-p no:cacheprovider), байткод не пишется
# (PYTHONDONTWRITEBYTECODE=1 у шага), поэтому общего изменяемого состояния между слотами нет.
BUNDLE=/tmp/gh-aw/agent/bundle
GIT_ID=(-c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com)
pytest_lock() { flock /tmp/pytest.lock "$@"; }
jg() { python3 -I -c 'import json,sys;v=json.load(open(sys.argv[1]))[sys.argv[2]];print(v if isinstance(v,str) else chr(10).join(v))' "$W/meta.json" "$1"; }

# вернуть worktree карточки на базу и убрать ветку ступени 0
stage0_reset() { git reset -q --hard; git clean -fdq; git checkout -q --detach "$BASE"; git branch -q -D "ghaw/$ID" 2>/dev/null; return 0; }

# ступень 0b: проверка готового патча до PR (тесты патча, сбор не хуже базы, старые тесты не правятся). 0 - ок, 10 - патч уходит в Aider (patch_merge), 11 - отказ карточки
# путь R (06.12 12:10 UTC): патч ступени 0 открывал PR без единой проверки - тесты PORT не собирались на claude/one, пачки Trunk из 8 падали и делились.
# каскад (владелец 06.12: «отдавать конфликтный патч в Aider в режиме патч merge»): красные тесты патча или сбор хуже базы - не провал, а ступень Aider с патчем-подсказкой.
stage0b_check() {
  local TF0 HF f m rc E0 E1
  mapfile -t TF0 < <(git diff --name-only --diff-filter=AM HEAD~1 HEAD -- tests | grep -E '(^|/)test_[^/]*\.py$')
  # патч только помощника тестов (кит tests/verify/<семья>/*_kit.py, файлов test_*.py нет): импорт помощника + сбор тестов ниже
  mapfile -t HF < <(git diff --name-only --diff-filter=AM HEAD~1 HEAD -- tests | grep -E '\.py$' | grep -vE '(^|/)(test_[^/]*|conftest)\.py$')
  echo "тесты патча: ${TF0[*]:-нет}; помощники тестов: ${HF[*]:-нет}"
  if git diff --name-only --diff-filter=MDR HEAD~1 HEAD -- tests | grep -E '(^|/)test_[^/]*\.py$' | grep -v '^tests/verify/' | grep -vxFf "$W/old_tests.lst" | grep -q .; then
    PORT_MSG="port:old_test_changed"; return 11; fi   # готовый патч не правит существующие тесты (old_tests - только у карточек шага кода)
  # fac-196: патч только с кодом - охранный тест строки лежит в verify ветки factory-gates (ROW-U249.v4, прогон 48220749476: port:no_tests, машина
  # занята ~8 мин, попытка списана). Тот же card2task.py, что у ступени 1 (card_prepare), накладывает verify в дерево, и ступень 0b гонит этот тест.
  # Нет теста и там - отказ port:no_tests, как раньше. Наложенные файлы убирает stage0_try после проверки.
  if [ ${#TF0[@]} -eq 0 ] && [ ${#HF[@]} -eq 0 ] && [ -z "$(git diff --name-only --diff-filter=D HEAD~1 HEAD)" ]; then
    flock /tmp/card2task.lock python3 -I "$W/card2task.py" --card "$W/card.json" --tree . --hint "$W/hint.patch" --task-test "$W/s0_tt.txt" --task-code "$W/s0_tc.txt" --meta "$W/s0_meta.json" > "$W/s0_c2t.txt" 2>&1
    mapfile -t TF0 < <(python3 -I -c 'import json,sys;m=json.load(open(sys.argv[1]));print(chr(10).join(m["test_files"]) if m.get("mode")=="patch" else "")' "$W/s0_meta.json" 2>/dev/null | grep .)
    [ ${#TF0[@]} -gt 0 ] && echo "тесты строки из verify factory-gates: ${TF0[*]}"
  fi
  if [ ${#TF0[@]} -gt 0 ]; then
    pytest_lock timeout 900 python -m pytest -q -p no:cacheprovider -n auto "${TF0[@]}" > "$W/port_t.txt" 2>&1; rc=$?; tail -n 15 "$W/port_t.txt"
    [ $rc -eq 0 ] || { PORT_MSG="port:card_tests_red rc=$rc"; return 10; }
  elif [ ${#HF[@]} -gt 0 ]; then
    for f in "${HF[@]}"; do
      m=${f%.py}; m=${m//\//.}
      python -c 'import importlib,sys; sys.path.insert(0,"."); importlib.import_module(sys.argv[1])' "$m" > "$W/imp0b.txt" 2>&1 || { tail -n 8 "$W/imp0b.txt"; PORT_MSG="port:helper_import $f"; return 11; }
      echo "импорт помощника $m: ok"
    done
  elif [ -n "$(git diff --name-only --diff-filter=D HEAD~1 HEAD)" ]; then
    echo "патч удаляет файлы, тестов в нём нет: проверка - сбор тестов не хуже базы (ниже)"   # ROW-H31-10.v2, ROW-fac-165.v2
  else
    PORT_MSG="port:no_tests"; return 11
  fi
  pytest_lock python -m pytest --collect-only -q -p no:cacheprovider tests > "$W/col1.txt" 2>&1; E1=$(grep -cE '^ERROR [^ :]+\.py' "$W/col1.txt")
  E0=0
  if [ "$E1" -gt 0 ]; then
    git worktree add -q --detach "/tmp/base0-$GHAW_SLOT" HEAD~1 && (cd "/tmp/base0-$GHAW_SLOT" && pytest_lock python -m pytest --collect-only -q -p no:cacheprovider tests > "$W/col0.txt" 2>&1)
    git worktree remove --force "/tmp/base0-$GHAW_SLOT" 2>/dev/null
    E0=$(grep -cE '^ERROR [^ :]+\.py' "$W/col0.txt" 2>/dev/null); E0=${E0:-0}
  fi
  echo "ошибок сбора тестов: база $E0, с патчем $E1"
  [ "$E1" -gt "$E0" ] && { grep -E '^ERROR [^ :]+\.py' "$W/col1.txt" | head -10; PORT_MSG="port:breaks_collection $E0 -> $E1"; return 10; }
  return 0
}

# ступень 0: готовый патч карточки без модели (git apply --3way) + ступень 0b. 0 - STATUS=ready, 1 - дальше ступень 1 (S0_MODE=patch_merge), 2 - STATUS=failed
stage0_try() {
  local r
  if ! { git checkout -q -b "ghaw/$ID" && git apply --index --3way "$W/hint.patch" && git "${GIT_ID[@]}" commit -q -m "$ID: ${TITLE//\"/}"; }; then
    # конфликт со свежими вливаниями: готовый патч - в Aider на перенос на текущую базу
    stage_mark port merge; stage0_reset; S0_MODE=patch_merge; echo "stage0=patch_merge: git apply --3way не принял готовый патч, он уйдёт в Aider на перенос на текущую базу"; return 1; fi
  PORT_MSG=; stage0b_check; r=$?
  git clean -fdq -- tests/verify   # файлы verify, наложенные для проверки (в коммите патча их нет)
  case $r in
    0) stage_mark port green; echo "ghaw-status port ok card=$ID" | tee -a "$GITHUB_STEP_SUMMARY"; STATUS=ready; return 0;;
    10) stage_mark port red; echo "::notice::$PORT_MSG -> Aider patch_merge"; echo "ghaw-status port $PORT_MSG -> aider card=$ID" | tee -a "$GITHUB_STEP_SUMMARY"; stage0_reset; S0_MODE=patch_merge; return 1;;
    *) stage_mark port red; echo "::warning::$PORT_MSG"; echo "ghaw-status port $PORT_MSG card=$ID" | tee -a "$GITHUB_STEP_SUMMARY"; stage0_reset; STATUS=failed; return 2;;
  esac
}

# ступень 1, подготовка: карточка -> тексты задач и файлы теста (готовый card2task.py, как есть). 0 - можно в код; иначе STATUS=failed
card_prepare() {
  flock /tmp/card2task.lock python3 -I "$W/card2task.py" --card "$W/card.json" --tree . --hint "$W/hint.patch" --task-test "$W/task_test.txt" --task-code "$W/task_code.txt" --meta "$W/meta.json" || { echo "card:bad_card"; STATUS=failed; return 1; }
  MODE=$(jg mode); TEST_PATH=$(jg test_path); mapfile -t TF < <(jg test_files | grep .); mapfile -t CODE < <(jg code_files | grep .)
  [ "$MODE" = card ] && TF=("$TEST_PATH")
  [ ${#TF[@]} -eq 0 ] && { echo "card:no_tests"; STATUS=failed; return 1; }
  # тесты из подсказки (новые файлы тестов патча-подсказки)
  if [ -s "$W/hint.patch" ] && [ "$MODE" = patch ]; then
    local inc=() f; for f in $(jg test_files_added); do inc+=("--include=$f"); done
    [ ${#inc[@]} -gt 0 ] && git apply "${inc[@]}" "$W/hint.patch" || true
  fi
  # тесты режима patch могли не приехать (патч-подсказка не лёг на новую базу, замер 05.12: 7 из 28 неудач - pytest rc=4
  # «file not found»): тогда это карточка без готового теста - тот же card2task без подсказки даёт режим card
  if [ "$MODE" = patch ]; then
    local miss=0; for f in "${TF[@]}"; do [ -e "${f%%::*}" ] || miss=1; done
    if [ $miss = 1 ]; then
      echo "patch:tests_missing -> card"; : > "$W/nohint"
      flock /tmp/card2task.lock python3 -I "$W/card2task.py" --card "$W/card.json" --tree . --hint "$W/nohint" --task-test "$W/task_test.txt" --task-code "$W/task_code.txt" --meta "$W/meta.json" || { echo "card:bad_card"; STATUS=failed; return 1; }
      MODE=$(jg mode); TEST_PATH=$(jg test_path); mapfile -t TF < <(jg test_files | grep .); mapfile -t CODE < <(jg code_files | grep .)
      [ "$MODE" = card ] && TF=("$TEST_PATH")
    fi
  fi
  return 0
}

# итог карточки в файлы $W/{status,branch,files,aider_meta.json}: их читает batch_results
card_finish() {
  echo "${STATUS:-failed}" > "$W/status"
  stage_mark final "${STATUS:-failed}"; echo "ghaw-status stages card=$ID trail=$(tr ' 
' ': ' < "$W/stages")" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"   # fac-197
  [ "$STATUS" = ready ] && { git rev-parse --abbrev-ref HEAD > "$W/branch"; git diff --name-only "$BASE" HEAD > "$W/files"; }
  [ -f "$W/meta.json" ] && python3 -I - "$W" "${TF[@]}" <<'PY'
import json, sys
w = sys.argv[1]; m = json.load(open(w + "/meta.json"))
json.dump({"affected_tests": [t for t in sys.argv[2:] if t.startswith("tests/")], "code_files": m.get("code_files", []), "test_files_added": m.get("test_files_added", []), "mode": m.get("mode")}, open(w + "/aider_meta.json", "w"))
PY
  write_ev
}

# одна карточка пачки, в подоболочке внутри её worktree: ступень 0 -> 0b -> (ступень 1: лестница Aider -> strong -> mini, одна попытка; best-of-3 только по attempts=3)
card_pipeline() {
  set +e; export PYTHONPYCACHEPREFIX=/tmp/pyc-c$1; D=$BUNDLE/$1; W=/tmp/ghaw-c$1; AH=/tmp/aider-c$1; export GHAW_SLOT=c$1
  ID=$(cat "$D/id"); TITLE=$(cat "$D/title"); CARD_JSON=$(cat "$D/card.json"); STATUS=; S0_MODE=; SLOT=0; BRN=ghaw/$ID; MODE=; TEST_PATH=; TF=(); CODE=(); PORT_MSG=
  mkdir -p "$AH"; cp "$D/hint.patch" "$W/hint.patch"; cp "$D/old_tests.lst" "$W/old_tests.lst"; printf '%s' "$CARD_JSON" > "$W/card.json"
  fail() { echo "::warning::$1"; case "$1" in infra:*) echo "sig=$1"; echo "$1" > "$W/status"; exit 1;; esac; echo failed > "$W/status"; exit 0; }
  local r=1
  [ -s "$W/hint.patch" ] && { stage0_try; r=$?; }
  if [ $r -eq 1 ]; then
    if card_prepare; then
      if [ "${ATTEMPTS:-1}" -ge 3 ]; then card_main; else SLOT=0 card_attempt; fi
    fi
  fi
  card_finish
}

# до установки aider/litellm: карточки без готового патча и без готового теста отказываются сразу (ранний отказ early_check.sh), остальные - в LIVE
batch_precheck() {
  N=$(cat "$BUNDLE/n"); ATTEMPTS=$(cat "$BUNDLE/attempts"); LIVE=(); local i Wc
  [ "$N" -gt 1 ] && ATTEMPTS=1   # best-of-3 - эскалация только для пачки из одной карточки
  for i in $(seq 1 "$N"); do Wc=/tmp/ghaw-c$i; mkdir -p "$Wc"; cp -p "$W"/* "$Wc"/ 2>/dev/null; rm -f "$Wc/status"
    if [ ! -s "$BUNDLE/$i/hint.patch" ]; then
      ( W=$Wc; CARD_JSON=$(cat "$BUNDLE/$i/card.json"); HINT_PATCH=; fail() { echo "$1"; exit 3; }; early_no_tests )
      [ $? -eq 3 ] && { echo failed > "$Wc/status"; echo "карточка $i ($(cat "$BUNDLE/$i/id")): ранний отказ без теста"; continue; }
    fi
    LIVE+=("$i")
  done
  echo "в пачке карточек: $N, в работу: ${#LIVE[@]}, попыток на карточку: $ATTEMPTS"
}

# все карточки пачки параллельно, по worktree на карточку (создаются по очереди: git worktree add держит замок репозитория)
batch_run() {
  BASE=$(git rev-parse HEAD); local i L2=() pids=()
  python3 -m pip install -q --disable-pip-version-check vulture > /dev/null 2>&1   # один раз до слотов: общий venv
  for i in "${LIVE[@]}"; do
    git worktree add -q --detach "/tmp/wt_c$i" "$BASE" && L2+=("$i") || { echo "карточка $i: worktree не создан"; echo failed > "/tmp/ghaw-c$i/status"; }
  done
  LIVE=("${L2[@]}")
  for i in "${LIVE[@]}"; do
    ( cd "/tmp/wt_c$i" && card_pipeline "$i" ) 2>&1 | sed -u "s/^/[c$i] /" | tee "/tmp/ghaw-c$i/slot.log" &
    pids+=($!); echo "карточка $i запущена: $(cat "$BUNDLE/$i/id")"
  done
  wait "${pids[@]}"   # только карточки: голый wait ждал бы и прокси LiteLLM (nohup &) вечно - проба 48046887727 висела до таймаута 80 мин
  for i in "${LIVE[@]}"; do git worktree remove --force "/tmp/wt_c$i" 2>/dev/null; done   # ветки ghaw/<id> остаются в репозитории для PR
}

# G7 (09.12, прогон 48296237864): база claude/one ушла вперёд, пока карточка шла, и безопасные выходы gh-aw не смогли переложить коммит
# (конфликт echo_sync/cm_kind.py после PR 953 и 955) - зелёный результат пропал, карточка вернулась только через reconciler и прогон с нуля.
# Перекладываем ветку карточки на свежую claude/one здесь, до PR: 0 - ветка на свежей базе (список файлов пересчитан), 3 - конфликт.
fresh_base() {
  local w=$1 br
  br=$(cat "$w/branch" 2>/dev/null) || return 0
  [ -n "$br" ] || return 0
  git fetch -q origin claude/one 2>/dev/null || return 0   # нет ответа - не мешаем, остаётся возврат через reconciler
  git merge-base --is-ancestor FETCH_HEAD "$br" 2>/dev/null && return 0
  local orig; orig=$(git rev-parse "$br")
  if ! { git checkout -q "$br" 2>/dev/null && git "${GIT_ID[@]}" rebase -q FETCH_HEAD >/dev/null 2>&1; }; then
    # fac-205 (круг 4, ROW-U159.v9: final:ready, но конфликт со свежей базой - зелёная правка пропала): штатный `git rebase -X theirs` кладёт строки карточки
    # на место конфликтных; результат принимается только если тест карточки на новой базе зелёный (stale_card_green), пачку проверит Trunk. Иначе - как раньше (3), ветка не тронута.
    git rebase --abort >/dev/null 2>&1; git checkout -q --detach "$orig" 2>/dev/null
    { git checkout -q "$br" 2>/dev/null && git "${GIT_ID[@]}" rebase -q -X theirs FETCH_HEAD >/dev/null 2>&1 && stale_card_green "$w"; } \
      || { git rebase --abort >/dev/null 2>&1; git checkout -q --detach "$orig" 2>/dev/null; git branch -q -f "$br" "$orig"; return 3; }
  fi
  git diff --name-only FETCH_HEAD "$br" > "$w/files"
}

# fac-205: тест карточки на новой базе (список - affected_tests из aider_meta.json карточки); нет списка - не принимаем
stale_card_green() {
  local t; mapfile -t t < <(python3 -I -c 'import json,sys;print(chr(10).join(json.load(open(sys.argv[1])).get("affected_tests") or []))' "$1/aider_meta.json" 2>/dev/null | grep .)
  [ ${#t[@]} -gt 0 ] && timeout 600 python -m pytest -x -q -p no:cacheprovider "${t[@]}" > "$1/stale_t.txt" 2>&1
}

# итог пачки: results.json для обвязки (Stage 2), имя артефакта улик. 1 - в пачке нет ни одной готовой карточки, а часть упала по сбою трубы:
# шаг красный, попытка не списывается (сбой трубы никогда не списывает попытку карточки)
batch_results() {
  local out cnt
  local i n; n=$(cat "$BUNDLE/n")
  for i in $(seq 1 "$n"); do   # G7: готовая карточка на устаревшей базе с конфликтом - сбой трубы (попытка не списывается), а не отказ карточки
    [ "$(cat "/tmp/ghaw-c$i/status" 2>/dev/null)" = ready ] || continue
    fresh_base "/tmp/ghaw-c$i"
    [ $? -eq 3 ] && { echo "infra:stale_base" > "/tmp/ghaw-c$i/status"; echo "ghaw-status stale_base card=$(cat "$BUNDLE/$i/id")" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"; }
  done
  out=$(python3 -I - "$BUNDLE" /tmp/gh-aw/agent/results.json <<'PY'
import json, os, sys
b, res = sys.argv[1], sys.argv[2]; n = int(open(b + "/n").read()); out = []; cnt = {"ready": 0, "already_done": 0, "infra": 0, "failed": 0}
rd = lambda p, d="": open(p, encoding="utf-8").read().strip() if os.path.exists(p) else d
for i in range(1, n + 1):
    w, d = "/tmp/ghaw-c%d" % i, "%s/%d" % (b, i)
    st = rd(w + "/status", "failed") or "failed"
    r = {"card_id": rd(d + "/raw_id"), "id": rd(d + "/id"), "title": rd(d + "/title"), "order": int(rd(d + "/order", "0") or 0), "status": st}
    sg = [l.strip().replace(" ", ":", 1) for l in rd(w + "/stages").splitlines() if l.strip()]   # fac-197: ступени и исходы попытки
    r["stages"] = sg; r["won_by"] = next((s.split(":")[0] for s in reversed(sg) if s.endswith(":green")), "") if st == "ready" else ""
    if st == "ready":
        r["branch"] = rd(w + "/branch"); r["files"] = rd(w + "/files").split()
        try: r["meta"] = json.load(open(w + "/aider_meta.json"))
        except Exception: r["meta"] = {}
    cnt["infra" if st.startswith("infra:") else st if st in cnt else "failed"] += 1
    out.append(r)
json.dump(out, open(res, "w"), ensure_ascii=False)
print(cnt["ready"], cnt["already_done"], cnt["infra"], cnt["failed"], out[0]["id"] if out else "card")
PY
)
  read -r NR ND NI NF FIRST <<< "$out"
  mkdir -p /tmp/ev; cp /tmp/gh-aw/agent/results.json /tmp/ev/results.json 2>/dev/null   # итог по карточкам - в артефакт улик (его читает задание pipe-flag)
  echo "ghaw-status batch ready=$NR already_done=$ND infra=$NI failed=$NF" | tee -a "$GITHUB_STEP_SUMMARY"
  local EVN="ev-$FIRST"; [ "$(cat "$BUNDLE/n")" -gt 1 ] && EVN="ev-$FIRST-b$(cat "$BUNDLE/n")"
  echo "ev_name=$EVN" >> "$GITHUB_OUTPUT"
  if [ "${NR:-0}" -eq 0 ] && [ "${ND:-0}" -eq 0 ] && [ "${NI:-0}" -gt 0 ]; then echo "sig=infra:batch_no_answer"; return 1; fi
  return 0
}
