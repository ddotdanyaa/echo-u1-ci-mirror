# Шаг кода и ворота карточки исполнителя gh-aw (ghaw-echo-worker.md, ступень 1): подключается через source, файл берётся с main при каждом
# запуске (правка без пересборки lock). Здесь: card_attempt - одна попытка карточки (код -> mswea -> ворота -> коммит; перенос из md без смены логики),
# card_main - k=3 независимые попытки той же карточки параллельно в git worktree (компас владельца П9: k независимых быстрых моделей ->
# детерминированный проверяющий). Победитель - первый слот с rc=0 после всех ворот и коммитом; остальные снимаются сразу.
# Ждёт от шага: T W CARD_JSON MODE TEST_PATH TF CODE ID STATUS S0_MODE; функции jg fail, готовые aider_step.sh/fast_tests.sh/mswea_step.sh/early_check.sh.

# тяжёлые прогоны pytest разных слотов идут по очереди (4 ядра, 16 ГБ на машину): обёртка берёт flock /tmp/pytest.lock на время вызова функции
wrap_locks() { local f; for f in "$@"; do eval "_orig_$(declare -f "$f")"
  eval "$f() { local _fd; exec {_fd}>/tmp/pytest.lock; flock \$_fd; _orig_$f \"\$@\"; local _r=\$?; exec {_fd}>&-; return \$_r; }"; done; }

# снять все процессы слота: подоболочка слота и любой потомок с GHAW_SLOT=N в окружении (timeout уводит aider в свою группу процессов - kill группы не берёт)
kill_slot() { local S=$1 p e
  [ -n "${SLOT_PID[$S]:-}" ] && kill -KILL "${SLOT_PID[$S]}" 2>/dev/null
  for e in /proc/[0-9]*/environ; do p=${e#/proc/}; p=${p%/environ}
    [ "$p" = "$$" ] && continue
    tr '\0' '\n' < "$e" 2>/dev/null | grep -qx "GHAW_SLOT=$S" && kill -KILL "$p" 2>/dev/null
  done; return 0; }

# улика по слотам: /tmp/ev/<card_id>.txt, артефакт ev-<card_id> грузит шаг workflow (имя - в выводе ev_name)
write_ev() { mkdir -p /tmp/ev; local S Wn f out=/tmp/ev/$ID.txt EVN
  EVN="ev-$(python3 -I -c 'import json,re,sys;print(re.sub(r"[\"\x27:<>|*?\\/\r\n]","_",str(json.loads(sys.argv[1]).get("card_id") or "card")))' "$CARD_JSON")"
  { echo "card=$ID mode=$MODE s0_mode=${S0_MODE:-} tests=${TF[*]}"
    for S in 1 2 3; do Wn=/tmp/ghaw-w$S; [ -d "$Wn" ] || continue
      echo; echo "=== slot $S (${SLOT_DESC[$S]:-}) status=$(cat "$Wn/status" 2>/dev/null || echo none) ==="
      grep -hE 'sig=|card:|port:' "$Wn/slot.log" 2>/dev/null | head -n 20
      echo "--- тест карточки, хвост падения (до 60 строк)"; { [ -s "$Wn/after.txt" ] && tail -n 60 "$Wn/after.txt" || tail -n 60 "$Wn/base.txt"; } 2>/dev/null
      echo "--- история Aider слота, 40 строк"; tail -n 40 "/tmp/aider$S/chat.history.md" 2>/dev/null | grep -vE '^(<<<<<<<|=======|>>>>>>>)' | cut -c1-300
      echo "--- mini-swe-agent слота, 40 строк"; tail -n 40 "$Wn/ms.log" 2>/dev/null | cut -c1-300
    done; } > "$out"
  echo "ev_name=$EVN" >> "$GITHUB_OUTPUT"; echo "улика: $out ($(wc -l < "$out") строк), артефакт $EVN"; }

# card_main: одна попытка (карточка без готового теста, тест уже зелёный, режим не patch) или k=3 параллельно
card_main() {
  if [ -n "${STATUS:-}" ] || [ "$MODE" != patch ] || [ ${#TF[@]} -eq 0 ] || [ -n "${GHAW_SINGLE:-}" ]; then SLOT=0 AH=/tmp/aider BRN=ghaw/$ID card_attempt; return; fi
  timeout 600 python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/pre.txt" 2>&1; local prc=$?
  [ $prc -ne 0 ] || { echo "pre: тест карточки зелёный на базе - одна попытка (already_done)"; SLOT=0 AH=/tmp/aider BRN=ghaw/$ID card_attempt; return; }
  python3 -m pip install -q --disable-pip-version-check vulture > /dev/null 2>&1   # один раз до слотов: общий venv
  local S Wn BASE MAIN; MAIN=$(pwd); BASE=$(git rev-parse HEAD); declare -gA SLOT_PID SLOT_DESC
  SLOT_DESC=([1]="Aider coder -> strong -> mini" [2]="mini-swe-agent сразу" [3]="Aider giga udiff")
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
  write_ev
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

card_attempt() {
AH=${AH:-/tmp/aider}; BRN=${BRN:-ghaw/$ID}; mkdir -p "$AH"
AOPT=(--model openai/coder --weak-model openai/fast --edit-format diff --no-show-model-warnings --yes-always --no-auto-commits --no-show-release-notes
      --no-dirty-commits --no-gitignore --no-analytics --no-check-update --no-stream --no-pretty --no-suggest-shell-commands --no-detect-urls --timeout 300
      --max-chat-history-tokens 128000 --input-history-file $AH/input.history --chat-history-file $AH/chat.history.md --llm-history-file $AH/llm.history)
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
      3) # попытка 3: Aider на группе giga (только GigaChat, без Gemma-хвоста coder), другой формат правки и карта репозитория
         NO_MSWEA=1; FIRST_MODEL=giga; EXTRA=(--map-tokens 1024)
         for i in "${!AOPT[@]}"; do [ "${AOPT[i]}" = diff ] && AOPT[i]=udiff; done
         echo "slot3: Aider giga, edit-format udiff, map-tokens 1024"; code_step ;;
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
      col_run "$W/col1.txt"; E1=$(grep -cE '^ERROR ' "$W/col1.txt")
      E0=0; if [ "$E1" -gt 0 ]; then on_base col_run "$W/col0.txt"; E0=$(grep -cE '^ERROR ' "$W/col0.txt" 2>/dev/null); E0=${E0:-0}; fi
      if [ "$E1" -gt "$E0" ]; then
        echo "card:breaks_collection $E0 -> $E1"
        { echo "Твоя правка ломает сбор других тестов (ошибок сбора было $E0, стало $E1):"; grep -E '^ERROR ' "$W/col1.txt" | head -20
          echo "Исправь код так, чтобы эти тесты снова собирались, а тест карточки остался зелёным. Тесты и conftest.py не меняй."; } > "$W/fixcol.txt"
        mapfile -t ED < <(git diff --name-only | grep -v '^tests/')
        timeout 600 aider "${AOPT[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q ${TF[*]}" --message-file "$W/fixcol.txt" "${RO[@]}" "${CODE[@]}" "${ED[@]}" || echo "aider rc=$?"
        rm -rf .aider* 2>/dev/null
        python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 5 "$W/after.txt"
        col_run "$W/col1.txt"; E1=$(grep -cE '^ERROR ' "$W/col1.txt")
        [ "$E1" -gt "$E0" ] && { echo "card:breaks_collection_after_fix $E0 -> $E1"; rc=9; }
      fi
    fi
    # правка не должна ломать быстрые тесты проекта (8 из 34 PR выкинуты Trunk за тесты, замер 06.12 07:00 UTC)
    [ $rc -eq 0 ] && fast_check
    [ $rc -eq 0 ] && keep_green_check   # keep_green: соседние тесты прошлой попытки остаются зелёными (aider_step.sh)
    [ $RC_CARD -eq 0 ] && [ $rc -ne 0 ] && [ "$MODE" = patch ] && [ -z "${NO_MSWEA:-}" ] && { source "$W/mswea_step.sh"; mswea_after_gates; }   # ворота не пройдены - ступень mini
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
