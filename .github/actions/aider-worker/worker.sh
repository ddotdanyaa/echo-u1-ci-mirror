#!/usr/bin/env bash
# Воркер станка (составное действие aider-worker): карточка -> ступень 0 (git apply --3way, без модели) -> [тест по testStrategy, красный на базе] ->
# Aider через LiteLLM (лестница, повтор пока красных меньше, две остановки подряд - ступень сильнее) -> соседние тесты -> статус.
# Среда: GITHUB_WORKSPACE (target/ - дерево цели на SHA базы), RUNNER_TEMP, GITHUB_ACTION_PATH, CARD_JSON, TARGET, BASE_SHA, HINT_PATCH, OVERLAY_PATCH, PRE_PATCH, ORDER, GROUP, DRILL, STAGE0_OFF, TEST_DIR, GATES_REF, GH_TOKEN (чтение поля patch и красного на базе), VERIFY=1 + PR (режим проверки: без модели, дифф PR gh-aw как hint, ступень 0 + соседи -> ready или hold).
set -uo pipefail
W="$GITHUB_WORKSPACE"; T="$RUNNER_TEMP"; WK="$GITHUB_ACTION_PATH"; TG="$W/target"; OUT="$W/_out"; mkdir -p "$OUT"
scrub() { sed -E 's/(sk-|AIza|Bearer |Basic |sk-or-v1-)[A-Za-z0-9_=+\/.-]{6,}/\1***/g'; }
export PYTHONDONTWRITEBYTECODE=1
PS=(":(exclude,glob)**/__pycache__/**" ":(exclude,glob)**/*.pyc" ":(exclude,glob).pytest_cache/**" ":(exclude,glob).aider*")
t0=$(date +%s); stamp() { echo "[t+$(( $(date +%s) - t0 ))s] $*"; }
fail() { echo "::error::sig=$1"; echo "sig=$1" > "$OUT/FAILED"; }
jget() { python3 -I -c 'import json,sys;v=json.load(open(sys.argv[1])).get(sys.argv[2]);print("" if v is None else v)' "$1" "$2"; }
jlist() { python3 -I -c 'import json,sys;print(chr(10).join(str(x) for x in json.load(open(sys.argv[1])).get(sys.argv[2],[])))' "$1" "$2"; }
printf '%s' "$CARD_JSON" > "$OUT/card.json"; printf '%s' "${HINT_PATCH:-}" > "$OUT/hint.patch"
# карточка-починка: поле patch = путь внутри ветки gates_ref (например queue/rejected/<ID>.patch); вход hint_patch важнее
PREF=$(python3 -I -c 'import json,sys;v=json.load(open(sys.argv[1])).get("patch");print(v if isinstance(v,str) and chr(10) not in v and not v.startswith("diff") else "")' "$OUT/card.json")
if [ ! -s "$OUT/hint.patch" ] && [ -n "$PREF" ]; then
  if gh api -H "Accept: application/vnd.github.raw" "repos/$GITHUB_REPOSITORY/contents/$PREF?ref=${GATES_REF:-factory-gates}" > "$OUT/hint.patch" 2> "$OUT/patchfetch.err" && [ -s "$OUT/hint.patch" ]; then echo "патч карточки-починки: $PREF ($(wc -c < "$OUT/hint.patch") байт)"
  else echo "::warning::патч $PREF не получен: $(head -c 200 "$OUT/patchfetch.err")"; : > "$OUT/hint.patch"; fi
fi
# режим проверки (VERIFY=1): патч берётся из PR gh-aw, модель не вызывается; зелёное - в ready, красное - в hold, как у остальных путей
if [ "${VERIFY:-}" = 1 ]; then
  [ -n "${PR:-}" ] || { fail card:bad_card; echo "verify без номера PR"; exit 1; }
  if gh api "repos/$GITHUB_REPOSITORY/pulls/$PR" -H "Accept: application/vnd.github.diff" > "$OUT/hint.patch" 2> "$OUT/prfetch.err" && [ -s "$OUT/hint.patch" ]; then echo "дифф PR #$PR: $(wc -c < "$OUT/hint.patch") байт"
  else echo "::error::sig=infra:pr_fetch"; echo "sig=infra:pr_fetch" > "$OUT/FAILED"; head -c 200 "$OUT/prfetch.err"; exit 1; fi
fi
# контракт карточки: поле test_patch = путь к патчу с тестом внутри gates_ref (его записал первый прогон, queue/contracts/<ID>.test.patch)
TPREF=$(python3 -I -c 'import json,sys;v=json.load(open(sys.argv[1])).get("test_patch");print(v if isinstance(v,str) and chr(10) not in v and not v.startswith("diff") else "")' "$OUT/card.json")
: > "$OUT/test.patch"
if [ -n "$TPREF" ]; then
  if gh api -H "Accept: application/vnd.github.raw" "repos/$GITHUB_REPOSITORY/contents/$TPREF?ref=${GATES_REF:-factory-gates}" > "$OUT/test.patch" 2> "$OUT/tpfetch.err" && [ -s "$OUT/test.patch" ]; then echo "контракт карточки (тест): $TPREF ($(wc -c < "$OUT/test.patch") байт)"
  else echo "::warning::test_patch $TPREF не получен: $(head -c 200 "$OUT/tpfetch.err")"; : > "$OUT/test.patch"; fi
fi
python3 -I "$WK/card2task.py" --testpatch "$OUT/test.patch" --card "$OUT/card.json" --tree "$TG" --hint "$OUT/hint.patch" --task-test "$OUT/task_test.txt" --task-code "$OUT/task_code.txt" --meta "$OUT/meta.json" --test-dir "${TEST_DIR:-tests}" || { fail card:bad_card; exit 1; }
ID=$(jget "$OUT/meta.json" id); MODE=$(jget "$OUT/meta.json" mode); TEST_PATH=$(jget "$OUT/meta.json" test_path)
echo "card=$ID mode=$MODE target=$TARGET base=$BASE_SHA drill=${DRILL:-none}"
cd "$TG" || exit 1
ORIG_BASE="$BASE_SHA"
# нестабильные тесты базы (red_base/<sha12>.json в gates_ref, поле flaky): соседи из этого списка не считаются
echo '{}' > "$OUT/red_base.json"; gh api -H "Accept: application/vnd.github.raw" "repos/$GITHUB_REPOSITORY/contents/red_base/${ORIG_BASE:0:12}.json?ref=${GATES_REF:-factory-gates}" > "$OUT/red_base.tmp" 2>/dev/null && [ -s "$OUT/red_base.tmp" ] && cp "$OUT/red_base.tmp" "$OUT/red_base.json"
git config user.email worker@example.invalid; git config user.name worker
CONTRACT=""; CLASS=""; CW=0; curfs=""; S0REASON=""; STATUS=red; REASON=""; APPLY=""; PSECS=0; PASSES=0; TIER=coder; S0=0; PRC=1; MISSING_JSON="[]"; BASE_SIG=""; NB_JSON="{}"; a0=$(date +%s.%N); a1=$a0
: > "$OUT/preflight.jsonl"; : > "$OUT/$ID.usage.jsonl"

# слои под правку: overlay (например KIT_tests) и предпосылка (PRE_*); применяются и фиксируются локально, дифф считается от них
for L in OVERLAY PRE; do
  v="${L}_PATCH"; lc=$(echo "$L" | tr A-Z a-z)
  if [ -n "${!v:-}" ]; then
    printf '%s' "${!v}" > "$OUT/$lc.patch"
    if git apply "$OUT/$lc.patch"; then git add -A && git commit -qm "$lc" && BASE_SHA=$(git rev-parse HEAD); echo "слой $lc применён, дифф от $BASE_SHA"; else fail card:${lc}_failed; exit 1; fi
  fi
done
# окружение тестов (pytest в своём venv, зависимости цели)
python3 -m venv "$T/vt" && "$T/vt/bin/pip" install --quiet --disable-pip-version-check "pytest==9.1.1" "pytest-xdist==3.8.0" "grimp==3.14" && { [ ! -f "$TG/.echo/requirements.txt" ] || "$T/vt/bin/pip" install --quiet --disable-pip-version-check -r "$TG/.echo/requirements.txt"; }
rt() { local o=$1; shift; timeout 600 "$T/vt/bin/python" -m pytest -q -p no:cacheprovider "$@" > "$o" 2>&1; local r=$?
  # пропуск или xfail теста карточки - не зелёный (модель могла заглушить тест через conftest)
  if [ "$r" = 0 ] && [ "${STRICT:-}" = 1 ] && tail -3 "$o" | grep -Eq '[0-9]+ (skipped|xfailed|xpassed)'; then echo "::warning::тесты карточки пропущены или xfail - не зелёный"; echo "SKIPPED_NOT_GREEN" >> "$o"; r=1; fi
  return $r; }
newfiles_clean() { while IFS= read -r f; do b=${f##*/}; case "$b" in *.*) ;; *) echo "::warning::удалён мусорный файл $f"; rm -f -- "$f";; esac; done < <(git ls-files --others --exclude-standard); }
mkdiff() { newfiles_clean; git add -N -- . "${PS[@]}" 2>/dev/null; git diff "$BASE_SHA" -- . "${PS[@]}" > "$OUT/$ID.patch"; }
apply_check() {
  git worktree add -q --detach "$T/vw" "$ORIG_BASE" 2>/dev/null
  ( cd "$T/vw" && for L in overlay pre; do [ ! -s "$OUT/$L.patch" ] || { git apply "$OUT/$L.patch" && git add -A && git commit -qm "$L"; }; done && git apply --check "$OUT/$ID.patch" ) && APPLY=clean || APPLY=FAILED
  echo "apply-check на базе (слой + предпосылка + дифф): $APPLY"
}
finish() { # итог: сводка, секреты, подпись, код выхода
  local rc=$1
  STATUS="$STATUS" REASON="$REASON" APPLY="$APPLY" PSECS="$PSECS" ORDER="${ORDER:-}" GROUP="${GROUP:-aider}" S0="$S0" PASSES="$PASSES" TIER="$TIER" PRC="$PRC" A0="$a0" A1="$a1" NB_JSON="$NB_JSON" MISSING_JSON="$MISSING_JSON" BASE_SIG="$BASE_SIG" CLASS="$CLASS" CONTRACT="$CONTRACT" python3 -I "$WK/summary.py" "$OUT" "$ID" | tee "$OUT/$ID.summary.txt"
  if grep -rEl '(AIza[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{16,}|Bearer [A-Za-z0-9._-]{16,})' "$OUT"; then echo "::error::sig=infra:secret_in_artifacts"; rm -rf "${OUT:?}"/*; exit 1; fi
  exit "$rc"
}

# ---- соседние тесты (одно место для всех путей: Aider, ступень 0, проверка PR gh-aw): тесты, доходящие до изменённого кода по цепочке импортов (neighbors.py, без потолка) ----
nbrun() { # nbrun <файл вывода> <тест>... ; параллельно (xdist), порядок по расстоянию сохраняется в очереди
  local o=$1; shift; timeout 1500 "$T/vt/bin/python" -m pytest -q -p no:cacheprovider -n 4 --dist loadfile "$@" > "$o" 2>&1; }
nbcheck() {
  REG=(); NB=(); NB_JSON='{"files":[],"regressions":[]}'
  mapfile -t CHG < <(git diff --name-only "$BASE_SHA" -- . "${PS[@]}")
  mapfile -t NB < <("$T/vt/bin/python" -I -X utf8 "$WK/neighbors.py" "$TG" "${TFILES[@]}" -- "${CHG[@]}" 2> "$OUT/neighbors.sel.txt")
  tail -3 "$OUT/neighbors.sel.txt"
  [ "${NB[0]:-}" = "" ] && NB=()
  # реестр всегда: тесты tests/registry/ ловят красные, которых нет в цепочке импортов (05.12: 48 из 49 новых красных Trunk)
  mapfile -t RG < <(ls tests/registry/test_*.py 2>/dev/null)
  for r in "${RG[@]}"; do [ -n "$r" ] || continue; printf '%s\n' "${NB[@]}" | grep -qxF "$r" || NB+=("$r"); done
  [ ${#NB[@]} -eq 0 ] && return 0
  nbrun "$OUT/neighbors.tests.txt" "${NB[@]}"; nrc=$?; echo "соседние тесты (${#NB[@]} файлов): rc=$nrc"; tail -2 "$OUT/neighbors.tests.txt"
  if [ "$nrc" != 0 ]; then
    # fac-153: в перепроверку - только тесты (путь.py::имя) и файлы с ошибкой сбора (путь.py). 05.12 строка журнала «ERROR echo-sync:settings.py:554 …»
    # попала в аргументы, перепроверка ответила «no tests ran», список обнулился, и PR 47 с красным test_w14_package ушёл в Trunk
    mapfile -t FAILS < <(grep -E '^(FAILED|ERROR) ' "$OUT/neighbors.tests.txt" | sed -E 's/^(FAILED|ERROR) //; s/ - .*//' | grep -E '^[^ ]+\.py(::|$)' | sort -u)
    NPARSED=${#FAILS[@]}
    # известные красные базы (red_base/<sha12>.json: flaky и failed, как у verdict) не считаются
    FL=$(python3 -I -c 'import json,sys;d=json.load(open(sys.argv[1]));print(chr(10).join(list(d.get("flaky",[]))+list(d.get("failed",{}))))' "$OUT/red_base.json" 2>/dev/null || true)
    if [ -n "$FL" ] && [ "$NPARSED" -gt 0 ]; then mapfile -t FAILS < <(printf '%s\n' "${FAILS[@]}" | grep -vxFf <(printf '%s\n' "$FL") || true); fi
    if [ ${#FAILS[@]} -gt 0 ] && [ "${FAILS[0]}" != "" ]; then
      # красное при параллельном прогоне перепроверяем по одному на изменённом дереве, затем сверяем с базой
      timeout 900 "$T/vt/bin/python" -m pytest -q -p no:cacheprovider --continue-on-collection-errors "${FAILS[@]}" > "$OUT/neighbors.serial.txt" 2>&1; src=$?
      # rc 0/1 - перепроверка решила; иначе (124 тайм-аут, 2-5 ошибка запуска) остаются все красные параллельного прогона
      if [ "$src" = 0 ] || [ "$src" = 1 ]; then
        mapfile -t FAILS < <(grep -E '^(FAILED|ERROR) ' "$OUT/neighbors.serial.txt" | sed -E 's/^(FAILED|ERROR) //; s/ - .*//' | grep -E '^[^ ]+\.py(::|$)' | sort -u)
      fi
      [ ${#FAILS[@]} -gt 0 ] && git worktree add -q --detach "$T/vw" "$ORIG_BASE" 2>/dev/null
      if [ ${#FAILS[@]} -gt 0 ]; then
        ( cd "$T/vw" && timeout 900 "$T/vt/bin/python" -m pytest -q -p no:cacheprovider --continue-on-collection-errors "${FAILS[@]}" > "$OUT/neighbors.base.txt" 2>&1 )
        for f in "${FAILS[@]}"; do grep -qE "^(FAILED|ERROR) ${f//\[/\[}( - |$)" "$OUT/neighbors.base.txt" 2>/dev/null || REG+=("$f"); done
      fi
    fi
    # новых красных нет - решает код выхода: 1 при разобранных красных - все известны базе; 5 - в соседях нет тестов;
    # 124 - таймаут (мост отдаёт PR на полную проверку Trunk, fac-151); иначе прогон не дошёл до конца - зелёным не считаем
    if [ ${#REG[@]} -eq 0 ]; then
      case "$nrc" in
        1) [ "$NPARSED" -gt 0 ] || REG+=("(не разобрано: rc=1)") ;;
        5) ;;
        124) REG+=("(таймаут соседей: ${#NB[@]} файлов)") ;;
        *) REG+=("(прогон соседей прерван: rc=$nrc)") ;;
      esac
    fi
  fi
  NB_JSON=$(python3 -I -c 'import json,sys;a=sys.argv[1:];i=a.index("--");print(json.dumps({"files":a[:i],"regressions":a[i+1:]},ensure_ascii=False))' "${NB[@]}" -- "${REG[@]}")
}

# ---- ступень 0: исходный патч без модели ----
STAGE0=no
if [ -s "$OUT/hint.patch" ] && [ "${STAGE0_OFF:-}" != 1 ] && { [ "$MODE" = patch ] || [ "${VERIFY:-}" = 1 ]; }; then
  if git apply --3way "$OUT/hint.patch" 2> "$OUT/stage0.err"; then
    mapfile -t T0 < <(python3 -I -c 'import json,sys,os;print(chr(10).join(f for f in json.load(open(sys.argv[1]))["test_files"] if os.path.isfile(f)))' "$OUT/meta.json")
    if [ ${#T0[@]} -eq 0 ]; then S0REASON="no_tests: в PR нет тестов, которые можно запустить"; fi
    if [ ${#T0[@]} -gt 0 ]; then
      STRICT=1 rt "$OUT/stage0.tests.txt" "${T0[@]}"; r0=$?; echo "ступень 0 (git apply --3way): тесты rc=$r0"; tail -3 "$OUT/stage0.tests.txt"
      [ "$r0" = 0 ] && STAGE0=yes || S0REASON="tests_red: тесты PR красные (или пропущены) на текущей базе: $(tail -1 "$OUT/stage0.tests.txt")"
    fi
  else echo "ступень 0: git apply --3way не лёг: $(head -c 300 "$OUT/stage0.err")"; S0REASON="patch_not_applicable: $(head -c 200 "$OUT/stage0.err" | tr -d "\n")"; fi
  if [ "$STAGE0" = no ]; then git reset -q --hard HEAD; git clean -fdq; fi
fi
if [ "$STAGE0" = yes ]; then
  S0=1; STATUS=ready; PRC=0; cp "$OUT/stage0.tests.txt" "$OUT/$ID.tests.txt"; mkdiff; apply_check
  [ "$APPLY" = clean ] || { STATUS=red; REASON=patch_not_applicable; fail card:patch_not_applicable; finish 1; }
  TFILES=("${T0[@]}"); nbcheck; NBR=0
  if [ ${#REG[@]} -gt 0 ]; then STATUS=regression; REASON="соседние тесты покраснели (по цепочке импортов): ${REG[*]:0:5}"; fail card:regression; finish 1; fi
  finish 0
fi
if [ "${VERIFY:-}" = 1 ]; then
  STATUS=red; REASON="${S0REASON:-stage0_failed}"; cp "$OUT/stage0.tests.txt" "$OUT/$ID.tests.txt" 2>/dev/null || : > "$OUT/$ID.tests.txt"; : > "$OUT/$ID.patch"; cp "$OUT/hint.patch" "$OUT/$ID.patch"
  fail card:verify_${REASON%%:*}; finish 1
fi
if [ -s "$OUT/test.patch" ]; then
  if git apply "$OUT/test.patch"; then echo "тест-контракт применён: новые проходы тест не пишут"; else STATUS=red; REASON="test_patch не лёг на базу"; fail card:contract_not_applicable; finish 1; fi
fi
CONTRACT=""; [ -s "$OUT/test.patch" ] && CONTRACT=given; CLASS=""; CW=0
# тесты из подсказки (только файлы test_files_added): без них нечем проверять
if [ -s "$OUT/hint.patch" ] && [ "$MODE" = patch ]; then
  inc=(); for f in $(python3 -I -c 'import json,sys;print(" ".join(json.load(open(sys.argv[1]))["test_files_added"]))' "$OUT/meta.json"); do inc+=("--include=$f"); done
  [ ${#inc[@]} -gt 0 ] && { git apply "${inc[@]}" "$OUT/hint.patch" && echo "тесты подсказки применены" || echo "::warning::тесты подсказки не применились"; }
fi
mapfile -t CODE < <(jlist "$OUT/meta.json" code_files)
[ "${CODE[0]:-}" = "" ] && CODE=()

# ---- учение (проверка запасных): ломаем ровно один вход ----
case "${DRILL:-}" in
  wrongname) unset GIGACHAT_API_KEY ;;
  hang) sed 's#https://api.aistudio.giga.chat/v1#http://10.255.255.1:81/v1#' "$WK/litellm/config.yaml" > "$T/config.drill.yaml"; export LITELLM_CONFIG="$T/config.drill.yaml" ;;
  allbad) for n in GIGACHAT_API_KEY GEMINI_API_KEY GEMINI_API_KEY_2 GOOGLE_API_KEY OPENROUTER_API_KEY COHERE_API_KEY; do export "$n=invalid-drill"; done ;;
esac
export PYTHONPATH="$WK/litellm"
stamp "start_proxy"; bash "$WK/scripts/start_proxy.sh" 2>&1 || { fail infra:no_proxy; REASON=no_proxy; STATUS=infra; finish 1; }
[ -f "$TG/.echo/requirements.txt" ] && export EXTRA_REQ="$TG/.echo/requirements.txt"
# предполётная проверка лестницы: один короткий вызов группы coder. Мёртвая лестница = сбой станка за минуты, а не зависание Aider.
stamp "preflight"; p0=$(date +%s.%N)
pc=$(curl -sS -m 290 -o "$T/pre.json" -w '%{http_code}' http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $(cat "$T/litellm.key")" -H 'Content-Type: application/json' -d '{"model":"coder","messages":[{"role":"user","content":"Say ok"}],"max_tokens":8}') || pc=000
p1=$(date +%s.%N); PSECS=$(python3 -I -c 'import sys;print(round(float(sys.argv[2])-float(sys.argv[1]),1))' "$p0" "$p1")
mv "$T/usage.jsonl" "$OUT/preflight.jsonl" 2>/dev/null || : > "$OUT/preflight.jsonl"
python3 -I - "$OUT/preflight.jsonl" "$p0" <<'PY'
import json, sys
t0 = float(sys.argv[2])
for l in open(sys.argv[1], encoding="utf8"):
    if l.strip():
        r = json.loads(l); print("preflight", r["event"], r.get("model"), "code=", r.get("code"), "t_end=+%.1fs" % (r["t_end"] - t0), "|", (r.get("error") or "")[:200].replace(chr(10), " "))
PY
echo "preflight http=$pc secs=$PSECS"
if [ "$pc" != 200 ]; then head -c 400 "$T/pre.json" | scrub; echo; fail infra:no_motors; STATUS=infra; REASON=no_motors; finish 1; fi

a0=$(date +%s.%N)
aider_run() { # $1 файл задачи, $2 тест-аргументы, остальное - ключи и файлы Aider
  local task=$1 targs=$2; shift 2
  timeout 480 bash "$WK/scripts/run_aider.sh" "$task" "$targs" "$@" >> "$OUT/aider.out.txt" 2>&1; return $?
}
read_args() { # --read по пути тестов и по файлам, где определены недостающие имена
  RD=(); local f; while IFS= read -r f; do [ -n "$f" ] && RD+=(--read "$f"); done < <(python3 -I "$WK/context.py" --tree "$TG" --tests "${TFILES[@]}" --missing "$OUT/cls.json" | python3 -I -c 'import json,sys;print(chr(10).join(json.load(sys.stdin)["read"]))')
}

# ---- режим card: сначала тест по testStrategy, красный на базе ----
if [ "$MODE" = card ]; then
  TFILES=("$TEST_PATH"); EDITC=()
  stamp "тест по testStrategy"
  for try in 1 2; do
    RD=(); while IFS= read -r f; do [ -n "$f" ] && RD+=(--read "$f"); done < <(python3 -I "$WK/context.py" --tree "$TG" --tests "$TEST_PATH" | python3 -I -c 'import json,sys;print(chr(10).join(json.load(sys.stdin)["read"]))')
    aider_run "$OUT/task_test.txt" "$TEST_PATH" --no-auto-test --map-tokens 2048 "${RD[@]}" "$TEST_PATH"
    [ -s "$TEST_PATH" ] && python3 -I -c 'import ast,sys;ast.parse(open(sys.argv[1],encoding="utf8").read())' "$TEST_PATH" 2>/dev/null && break
    echo "::warning::тест не написан или не разбирается (попытка $try)"; rm -f -- "$TEST_PATH"
  done
  if [ ! -s "$TEST_PATH" ]; then STATUS=red; REASON=no_test_written; mkdiff; fail card:no_test_written; a1=$(date +%s.%N); cp "$T/usage.jsonl" "$OUT/$ID.usage.jsonl" 2>/dev/null; : > "$OUT/$ID.tests.txt"; finish 1; fi
else
  mapfile -t TFILES < <(python3 -I -c 'import json,sys,os;print(chr(10).join(f for f in json.load(open(sys.argv[1]))["test_files"] if os.path.isfile(f)))' "$OUT/meta.json")
  [ ${#TFILES[@]} -eq 0 ] && { fail card:no_tests; STATUS=red; REASON=no_tests; finish 1; }
fi
mkdir -p "$T/tsnap"; for f in "${TFILES[@]}"; do mkdir -p "$T/tsnap/$(dirname "$f")"; cp "$f" "$T/tsnap/$f"; done

# ---- красный на базе (проверка самого теста) ----
rt "$OUT/base.tests.txt" "${TFILES[@]}"; brc=$?
python3 -I "$WK/classify.py" "$OUT/base.tests.txt" > "$OUT/cls.json"
BASE_SIG=$(jget "$OUT/cls.json" signature); echo "тест на базе: rc=$brc подпись=$BASE_SIG красных=$(jget "$OUT/cls.json" red) недостающее=$(jget "$OUT/cls.json" missing)"
# карточка без тестов: тест, красный на базе по верной причине (утверждение или имя, которое карточка велит создать), - контракт карточки; неверная причина (синтаксис, фикстура, чужой модуль) - один переписанный тест
right_reason() { python3 -I -c 'import json,sys;c=json.load(open(sys.argv[1]));s=c["signature"];m=c.get("missing",[]);ok=s in ("assert","AttributeError","NameError") or (s in ("ImportError","ModuleNotFoundError") and any(x.startswith(("echo_sync.","attr:","name:","toyproj.")) for x in m));print("1" if ok else "0")' "$OUT/cls.json"; }
if [ "$MODE" = card ] && [ -z "$CONTRACT" ] && [ "$brc" != 0 ] && [ "$(right_reason)" = 0 ]; then
  echo "тест красный по неверной причине ($BASE_SIG): переписываю один раз"
  { cat "$OUT/task_test.txt"; echo; echo "Прошлый тест не годится: он падает не на проверке поведения, а с ошибкой '$BASE_SIG' (кода проекта это не касается). Вывод:"; tail -40 "$OUT/base.tests.txt" | cut -c1-300; echo "Перепиши файл $TEST_PATH целиком: тест должен падать только на утверждении или на имени, которое надо создать в коде."; } > "$OUT/task_test2.txt"
  cp "$TEST_PATH" "$OUT/test_try1.py" 2>/dev/null; rm -f -- "$TEST_PATH"
  RD=(); while IFS= read -r f; do [ -n "$f" ] && RD+=(--read "$f"); done < <(python3 -I "$WK/context.py" --tree "$TG" --tests "$TEST_PATH" | python3 -I -c 'import json,sys;print(chr(10).join(json.load(sys.stdin)["read"]))')
  aider_run "$OUT/task_test2.txt" "$TEST_PATH" --no-auto-test --map-tokens 2048 "${RD[@]}" "$TEST_PATH"
  if [ -s "$TEST_PATH" ] && python3 -I -c 'import ast,sys;ast.parse(open(sys.argv[1],encoding="utf8").read())' "$TEST_PATH" 2>/dev/null; then
    cp "$TEST_PATH" "$T/tsnap/$TEST_PATH"; rt "$OUT/base.tests.txt" "${TFILES[@]}"; brc=$?; python3 -I "$WK/classify.py" "$OUT/base.tests.txt" > "$OUT/cls.json"; BASE_SIG=$(jget "$OUT/cls.json" signature)
    echo "тест на базе (2-я попытка): rc=$brc подпись=$BASE_SIG красных=$(jget "$OUT/cls.json" red)"
  else cp "$OUT/test_try1.py" "$TEST_PATH" 2>/dev/null; fi
fi
if [ "$MODE" = card ] && [ -z "$CONTRACT" ] && [ "$brc" != 0 ] && [ "$brc" != 5 ]; then
  if [ "$(right_reason)" = 1 ]; then
    CONTRACT=right; git add -N -- "$TEST_PATH" 2>/dev/null; git diff -- "$TEST_PATH" > "$OUT/$ID.test.patch"; echo "тест-контракт сохранён ($(wc -c < "$OUT/$ID.test.patch") байт)"
  else CONTRACT=weak; fi
fi
if [ "$brc" = 0 ]; then
  STATUS=already_done; REASON="тест карточки зелёный на базе: поведение уже есть"; PRC=0; a1=$(date +%s.%N); cp "$OUT/base.tests.txt" "$OUT/$ID.tests.txt"; cp "$T/usage.jsonl" "$OUT/$ID.usage.jsonl" 2>/dev/null; : > "$OUT/$ID.patch"; APPLY=none
  MISSING_JSON="[]"; finish 0
fi
if [ "$brc" = 5 ]; then STATUS=red; REASON=no_tests_collected; fail card:no_test_written; a1=$(date +%s.%N); : > "$OUT/$ID.tests.txt"; cp "$T/usage.jsonl" "$OUT/$ID.usage.jsonl" 2>/dev/null; finish 1; fi

# ---- код: проходы Aider, пока красных меньше; два прохода без снижения - ступень сильнее ----
[ ${#CODE[@]} -eq 0 ] && mapfile -t CODE < <(python3 -I "$WK/context.py" --tree "$TG" --tests "${TFILES[@]}" --card "$OUT/card.json" --want-edit | python3 -I -c 'import json,sys;print(chr(10).join(json.load(sys.stdin)["edit"]))')
[ "${CODE[0]:-}" = "" ] && CODE=()
echo "файлы для правки: ${CODE[*]:-(карта репозитория)}"
failset() { grep -E '^(FAILED|ERROR) ' "$1" | sed -E 's/^(FAILED|ERROR) //; s/ - .*//' | sort | tr '\n' ' '; }
prevfs=$(failset "$OUT/base.tests.txt"); prevred=$(jget "$OUT/cls.json" red); nochg=0
TESTARGS="${TFILES[*]}"; best=999999; stall=0; green=0; dl=$(( $(date +%s) + ${DEADLINE_S:-1500} )); last="$OUT/base.tests.txt"
while [ "$PASSES" -lt "${MAXPASSES:-6}" ] && [ "$(date +%s)" -lt "$dl" ]; do
  PASSES=$((PASSES+1)); stamp "проход $PASSES ступень=$TIER"
  { cat "$OUT/task_code.txt"; if [ "$PASSES" -gt 1 ] || [ "$brc" != 0 ]; then echo; echo "Вывод теста сейчас (хвост), он красный - исправь причину в коде, тест не меняй:"; tail -70 "$last" | cut -c1-400; fi; } > "$OUT/task_pass.txt"
  read_args
  MA=(); [ "$TIER" = strong ] && MA=(--model openai/strong)
  EXTRA=(); [ ${#CODE[@]} -eq 0 ] && EXTRA=(--map-tokens 2048)
  RO=(); for f in "${TFILES[@]}"; do RO+=(--read "$f"); done
  aider_run "$OUT/task_pass.txt" "$TESTARGS" "${MA[@]}" "${EXTRA[@]}" "${RD[@]}" "${RO[@]}" "${CODE[@]}"; arc=$?
  rm -rf .aider.tags.cache* 2>/dev/null
  for f in "${TFILES[@]}"; do cmp -s "$f" "$T/tsnap/$f" || { echo "::warning::тест $f изменён моделью - возвращён"; cp "$T/tsnap/$f" "$f"; }; done
  STRICT=1 rt "$OUT/pass$PASSES.tests.txt" "${TFILES[@]}"; prc=$?; last="$OUT/pass$PASSES.tests.txt"
  python3 -I "$WK/classify.py" "$last" > "$OUT/cls.json"; red=$(jget "$OUT/cls.json" red)
  echo "проход $PASSES: aider rc=$arc тесты rc=$prc красных=$red подпись=$(jget "$OUT/cls.json" signature)"
  if [ "$prc" = 0 ]; then green=1; break; fi
  curfs=$(failset "$last")
  if [ "$curfs" = "$prevfs" ] && [ "${red:-1}" = "$prevred" ]; then nochg=$((nochg+1)); else nochg=0; fi
  prevfs=$curfs; prevred=$red
  if [ "$nochg" -ge 2 ]; then CW=1; echo "два прохода без сдвига (те же красные тесты, то же число): стоп, контракт карточки слабый"; break; fi
  if [ "${red:-1}" -lt "$best" ]; then best=$red; stall=0; else stall=$((stall+1)); fi
  if [ "$stall" -ge 2 ]; then
    if [ "$TIER" = coder ]; then TIER=strong; stall=0; echo "два прохода без снижения: ступень сильнее (strong)"; else echo "два прохода без снижения на сильной ступени: стоп"; break; fi
  fi
done
a1=$(date +%s.%N)
scrub < "$OUT/aider.out.txt" > "$OUT/a.tmp"; mv "$OUT/a.tmp" "$OUT/$ID.aider.log"; rm -f "$OUT/aider.out.txt"; tail -15 "$OUT/$ID.aider.log"
cp "$T/usage.jsonl" "$OUT/$ID.usage.jsonl" 2>/dev/null || : > "$OUT/$ID.usage.jsonl"
cp "$last" "$OUT/$ID.tests.txt"; PRC=$prc
MISSING_JSON=$(python3 -I -c 'import json,sys;print(json.dumps(json.load(open(sys.argv[1]))["missing"],ensure_ascii=False))' "$OUT/cls.json")
mkdiff; apply_check
grep -q '"ok"' "$OUT/$ID.usage.jsonl" 2>/dev/null || { STATUS=infra; REASON=no_motors; fail infra:no_motors; finish 1; }
if [ "$CW" = 1 ]; then
  NREQ=$(wc -l < "$OUT/$ID.usage.jsonl" | tr -d ' '); STATUS=red; CLASS=contract_weak
  REASON="contract_weak: $PASSES прохода подряд без сдвига (красные: $(echo "$curfs" | cut -c1-200)); потрачено вызовов модели: $NREQ; тест-контракт: ${CONTRACT:-нет}"
  fail card:contract_weak; finish 1
fi
[ -s "$OUT/$ID.patch" ] || { STATUS=red; REASON=no_diff; fail card:no_diff; finish 1; }
[ "$APPLY" = clean ] || { STATUS=red; REASON=patch_not_applicable; fail card:patch_not_applicable; finish 1; }
[ "$green" = 1 ] || { STATUS=red; REASON="тесты красные после $PASSES проходов (подпись $(jget "$OUT/cls.json" signature))"; fail card:tests_red; finish 1; }

nbcheck
NBR=0
while [ ${#REG[@]} -gt 0 ] && [ "${REG[0]:0:1}" != "(" ] && [ "$NBR" -lt 2 ] && [ "$PASSES" -lt "${MAXPASSES:-6}" ] && [ "$(date +%s)" -lt "$dl" ]; do
  NBR=$((NBR+1)); PASSES=$((PASSES+1)); stamp "проход $PASSES (соседи) ступень=$TIER: ${REG[*]:0:4}"
  { cat "$OUT/task_code.txt"; echo; echo "Тест карточки уже зелёный, но соседние тесты, зелёные на базе, покраснели: ${REG[*]}"; echo "Исправь код так, чтобы были зелёными и тест карточки, и эти тесты; тесты не меняй. Вывод соседей (хвост):"; tail -90 "$OUT/neighbors.tests.txt" | cut -c1-400; } > "$OUT/task_pass.txt"
  RD=(); RO=(); for f in "${TFILES[@]}"; do RO+=(--read "$f"); done
  for f in $(printf '%s\n' "${REG[@]}" | sed 's/::.*//' | sort -u); do [ -f "$f" ] && RO+=(--read "$f"); done
  mapfile -t CE < <(printf '%s\n' "${CODE[@]}" "${CHG[@]}" | grep -v '^$' | grep -v '^tests/' | sort -u)
  MA=(); [ "$TIER" = strong ] && MA=(--model openai/strong)
  aider_run "$OUT/task_pass.txt" "$TESTARGS ${REG[*]}" "${MA[@]}" "${RO[@]}" "${CE[@]}"; arc=$?
  rm -rf .aider.tags.cache* 2>/dev/null
  for f in "${TFILES[@]}"; do cmp -s "$f" "$T/tsnap/$f" || { echo "::warning::тест $f изменён моделью - возвращён"; cp "$T/tsnap/$f" "$f"; }; done
  STRICT=1 rt "$OUT/pass$PASSES.tests.txt" "${TFILES[@]}"; prc=$?; last="$OUT/pass$PASSES.tests.txt"; echo "проход $PASSES (соседи): aider rc=$arc тесты карточки rc=$prc"
  if [ "$prc" != 0 ]; then green=0; break; fi
  nbcheck
done
if [ "$NBR" -gt 0 ]; then
  scrub < "$OUT/aider.out.txt" >> "$OUT/$ID.aider.log" 2>/dev/null; rm -f "$OUT/aider.out.txt"
  cp "$T/usage.jsonl" "$OUT/$ID.usage.jsonl" 2>/dev/null; cp "$last" "$OUT/$ID.tests.txt"; PRC=$prc
  mkdiff; apply_check
  [ -s "$OUT/$ID.patch" ] || { STATUS=red; REASON=no_diff; fail card:no_diff; finish 1; }
  [ "$APPLY" = clean ] || { STATUS=red; REASON=patch_not_applicable; fail card:patch_not_applicable; finish 1; }
  [ "$green" = 1 ] || { STATUS=red; REASON="после прохода по соседям тест карточки покраснел"; fail card:tests_red; finish 1; }
fi
if [ ${#REG[@]} -gt 0 ]; then STATUS=regression; REASON="соседние тесты покраснели (после $NBR доп. проходов): ${REG[*]:0:5}"; fail card:regression; finish 1; fi
STATUS=ready; finish 0
