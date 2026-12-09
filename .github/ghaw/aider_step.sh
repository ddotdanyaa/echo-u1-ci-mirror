# Шаг кода исполнителя gh-aw (ghaw-echo-worker.md, ступень 1): подключается через source; файл берётся с main при каждом запуске
# (как fast_tests.sh и test_imports.py) - правка шага без пересборки lock. Переменные шага: AOPT EXTRA TF RO CODE0 ATO W rc SECONDS.

# code_step: файлы правки - модули и пути из теста карточки и его помощников (test_imports.py), проход coder; тест красный - проход strong
code_step() { CODE=("${CODE0[@]}")
  mapfile -t TIMP < <(python3 -I "$W/test_imports.py" "${TF[@]}" 2>/dev/null)
  # бюджет контекста Aider (замер 06.12, 23 запуска rc=124: запрос 170-280 тыс. токенов - все импорты теста целиком, 8-36 файлов, 429 по токенам в минуту):
  # импорты теста - пока сумма не больше AIDER_FILES_BYTES; остальные Aider добавит сам по упоминанию (--yes-always)
  local used=0 sz f bud=${AIDER_FILES_BYTES:-130000}
  # fac-200: один отбор code_rank по всем кандидатам (файлы карточки и импорты теста с помощниками); прежний порядок открытия занимал бюджет
  # мелкими помощниками (__init__, settings, diagnostics), а правимый большой файл (controlled_media.py, 170 КБ) в чат не попадал
  pick_code_files "$bud"
  for f in "${CODE[@]}"; do sz=$(wc -c < "$f" 2>/dev/null || echo 0); used=$((used+sz)); done
  echo "контекст Aider: $used байт в ${#CODE[@]} файлах (бюджет $bud)"
  echo "файлы правки: ${CODE[*]:-нет} (из импортов теста ${#TIMP[@]})"
  # fac-203: текст падения (assert, ожидаемое и фактическое) - в первое сообщение coder: task_code.txt (card2task.py) даёт только имена файлов
  # теста, падение шло к модели после первой правки (замер 09.12: «Since I can't see the actual test failures»). Тест и кит - --read вне бюджета.
  timeout 120 python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/first_fail.txt" 2>&1
  { echo; echo "Падение теста карточки сейчас (pytest -x -q, последние строки: assert, ожидаемое и фактическое):"; grep -E '^E  |^>|Error|assert|FAILED' "$W/first_fail.txt" | tail -n 30; } >> "$W/task_code.txt"
  aider_code "${FIRST_MODEL:-coder}" "$ATO" "$W/task_code.txt"
  # лестница моделей роутера (.github/litellm/config.yaml, «ступень сильнее»): тест красный после coder - один проход strong
  # (Gemini Flash -> Pro -> хвост) поверх правок, с текстом падения; квоты и отказы - штатные fallbacks/cooldown LiteLLM
  # coder упёрся в предел времени (rc=124: квоты/429, а не красный тест) - такой же второй проход strong не запускаем (замер: 2 x 600 с впустую)
  if [ $rc -ne 0 ] && [ "${LAST_ARC:-0}" -ne 124 ] && [ $SECONDS -lt 1800 ]; then
    echo "шаг кода: тест красный после coder - ступень strong"
    { cat "$W/task_code.txt"; echo; echo "Прошлая попытка другой модели не сделала тест зелёным. Его падение сейчас:"
      grep -E '^E  |Error|assert|FAILED' "$W/after.txt" | head -20; echo "Правки прошлой попытки уже в файлах - исправь или замени их."; } > "$W/task_strong.txt"
    aider_code strong 600 "$W/task_strong.txt"
  elif [ $rc -ne 0 ]; then declare -F stage_mark >/dev/null && stage_mark strong skip   # fac-197: coder упёрся в срок или нет времени - strong не звали
  fi
}

# pick_code_files <бюджет>: CODE (файлы карточки) + TIMP (импорты теста и помощников) -> CODE, один отбор code_rank; сбой отбора - все кандидаты
pick_code_files() {
  local bud=$1 f ALL=("${CODE[@]}") CR=()
  for f in "${TIMP[@]}"; do f=${f//[[:cntrl:]]/}; [ -n "$f" ] || continue; case " ${ALL[*]} " in *" $f "*) ;; *) ALL+=("$f");; esac; done
  [ ${#ALL[@]} -gt 1 ] && mapfile -t CR < <(code_rank "$bud" "${#TF[@]}" "${#CODE[@]}" "${TF[@]}" "${ALL[@]}" | tr -d '\r')
  if [ ${#CR[@]} -gt 0 ]; then CODE=("${CR[@]}"); else CODE=("${ALL[@]}"); fi
}

# code_rank: отбор файлов карточки в бюджет контекста (зовёт code_step)
code_rank() { python3 -I - "$@" <<'PY'
# Файлы карточки для Aider в пределах бюджета контекста (aider_step.sh, code_step). Вход: бюджет_байт N тест_1..тест_N файл_1..файл_K.
# Всё помещается - список как есть. Иначе порядок: продукт раньше tests/, файлы самой карточки (первые K) раньше импортов теста, затем класс из текста теста
# только у файла, который целиком помещается в бюджет, затем порядок кандидатов; файлы берутся, пока сумма в бюджете, первый - всегда (кроме файла вне карточки больше бюджета).
# Выход: файлы по строке; отброшенные - в stderr. Вход: бюджет_байт N K тест_1..тест_N файл_1..файл_M (K файлов карточки первыми).
# fac-204 (замер 09.12, 17 влитых ROW-PR): вес +3 за класс из текста теста (fac-200) без учёта размера и карточки - охранные тесты пишут «through the real
# ControlledMedia» почти всегда, и фасад в 170 КБ занимал весь бюджет вместо файлов карточки: в чат попадало 8 из 26 изменённых файлов, теперь 15 из 26, выбор в бюджете.
import ast, os, sys

bud, n, k = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
tests, code = sys.argv[4:4 + n], sys.argv[4 + n:]

def raw(p):
    try:
        return open(p, encoding="utf8").read()
    except Exception:
        return ""


# класс, названный в тексте теста («through the real ControlledMedia»), - вес только у файла, который целиком помещается в бюджет (fac-204): фасад больше бюджета не вытесняет остальных
said = " ".join(raw(t) for t in tests)


def score(p):
    try:
        tr = ast.parse(raw(p))
    except Exception:
        return 0
    return 3 * len({x.name for x in ast.walk(tr) if isinstance(x, ast.ClassDef) and x.name in said}) if os.path.getsize(p) <= bud else 0


size = {p: os.path.getsize(p) if os.path.isfile(p) else 0 for p in code}
if sum(size.values()) <= bud:
    out = code
else:
    # один отбор и для продукта, и для старых тестов карточки (E58 07.12: 6 старых тестов по 50-100 КБ); не взятое Aider добавит сам по упоминанию
    out, tot = [], 0
    # сначала продукт (правка карточки - в продукте; кит теста может брать помощников из старых тестов - E58), затем порядок карточки
    for i, p in enumerate(sorted(code, key=lambda p: (p.startswith("tests/"), code.index(p) >= k, -score(p) if code.index(p) >= k else 0, code.index(p)))):
        # первый - всегда, кроме файла вне карточки больше бюджета при наличии помещающихся (фасад 170 КБ занимал весь чат); файл, названный карточкой, остаётся первым
        big_extra = code.index(p) >= k and size[p] > bud and any(size[q] <= bud for q in code)
        if (i or big_extra) and tot + size[p] > bud:
            print("вне бюджета контекста (файл карточки): %s (%d байт)" % (p, size[p]), file=sys.stderr)
            continue
        out.append(p)
        tot += size[p]
print(os.linesep.join(out))
PY
}

# aider_code <модель роутера> <секунды> <файл задания>: Aider с авто-тестом по тесту карточки, затем прогон теста (rc, after.txt)
aider_code() { local m=$1 t=$2 msg=$3 a ao=("${AOPT[@]/openai\/coder/openai\/$1}")
  aider_run() { timeout "$t" aider "${ao[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q ${TF[*]}" \
    --auto-lint --lint-cmd "python: ruff check --select F821,F822,F823" --message-file "$msg" "${RO[@]}" "${CODE[@]}" 2>&1 | tee "$W/aider_code.log"; local pr=${PIPESTATUS[0]}
    cat "$W/aider_code.log" >> "$W/aider_all.log"   # журнал всех проходов Aider: фильтр mswea_gate ищет в нём «Tokens:» (был ли хоть один ответ модели)
    return "$pr"; }
  aider_run; a=$?
  # 06.12: ответ GigaChat с вызовом функции роняет подсчёт истории Aider (json.dumps Function в summarize_start; E08.2, PORT-U94.5);
  # правки уже на диске - тот же вызов ещё раз с чистой историей
  if [ $a -ne 0 ] && grep -q "is not JSON serializable" "$W/aider_code.log"; then echo "aider: сбой истории (вызов функции в ответе модели) - повтор"; aider_run; a=$?; fi
  LAST_ARC=$a; [ $a -eq 0 ] || echo "aider rc=$a ($m)"
  rm -rf .aider* 2>/dev/null; find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 15 "$W/after.txt"
  declare -F stage_mark >/dev/null && stage_mark "$m" "$([ $rc -eq 0 ] && echo green || { [ $a -eq 124 ] && echo timeout || echo red; })"   # fac-197: исход ступени coder/strong
}

# stage0=patch_merge (владелец 06.12: «применить именно этот готовый diff на текущую базу, а не придумывать решение заново»): ступень 0 не наложила
# патч через git apply --3way (конфликт со свежими вливаниями). Готовый diff идёт в Aider: патч - только чтение, правятся файлы патча, задание - перенос.
# Зовётся после source этого файла, до code_step; меняет CODE0, RO и $W/task_code.txt. Дальше те же ворота и тесты карточки.
patch_merge_prepare() {
  [ -s "$W/hint.patch" ] || return 0
  echo "stage0=patch_merge: Aider переносит готовый патч на текущую базу (патч - только чтение)"
  local f PMF; mapfile -t PMF < <(sed -nE 's#^diff --git a/[^ ]+ b/([^ ]+).*#\1#p' "$W/hint.patch" | grep -vE '^tests/|(^|/)(test_[^/]*|conftest)\.py$' | sort -u)
  for f in "${PMF[@]}"; do case " ${CODE0[*]} " in *" $f "*) ;; *) CODE0+=("$f");; esac; done
  RO+=(--read "$W/hint.patch"); EXTRA=(--map-tokens 0)
  sed '/^Подсказка: прежний патч/,$d' "$W/task_code.txt" > "$W/task_merge.txt"
  { echo; echo "ГОТОВЫЙ ПАТЧ этой карточки лежит в чате только для чтения (hint.patch): он не наложился на текущий код из-за конфликта со свежими правками."
    echo "Задача: перенеси именно этот diff на текущий код файлов из чата: сохрани смысл и каждое изменение патча, разреши конфликт со свежими правками (текущий код - основа), других изменений не делай и своего решения не придумывай."
    echo "Файлы теста и сам hint.patch не меняй. Ответ - только блоки SEARCH/REPLACE."; } >> "$W/task_merge.txt"
  mv "$W/task_merge.txt" "$W/task_code.txt"
}

# keep_green: node id соседних тестов, которые прошлая попытка сломала в Trunk (поле задания keep_green в $W/meta.json, не affected_tests).
# После правки они обязаны остаться зелёными: красные - один повтор Aider с выводом падения, потом failed с sig=card:breaks_keep_green. Нет поля - ничего не делает.
keep_green_check() {
  local KG; mapfile -t KG < <(python3 -I -c 'import json,sys;v=json.load(open(sys.argv[1])).get("keep_green") or [];print(chr(10).join(v if isinstance(v,list) else [v]))' "$W/meta.json" 2>/dev/null | grep .)
  [ ${#KG[@]} -gt 0 ] || return 0
  timeout 600 python -m pytest -q -p no:cacheprovider "${KG[@]}" > "$W/kg.txt" 2>&1; local krc=$?; tail -n 8 "$W/kg.txt"
  [ $krc -eq 0 ] && { echo "keep_green: ${#KG[@]} тестов зелёные"; return 0; }
  echo "keep_green: красные (rc=$krc) - один повтор Aider с выводом падения"
  { echo "Твоя правка ломает соседние тесты, которые были зелёными на базе и должны остаться зелёными (keep_green): ${KG[*]}"; echo "Падение:"; grep -E '^E  |Error|assert|FAILED' "$W/kg.txt" | head -25
    echo "Исправь код так, чтобы эти тесты снова проходили, а тест карточки остался зелёным. Тесты и conftest.py не меняй."; } > "$W/fixkg.txt"
  local ED; mapfile -t ED < <(git diff --name-only | grep -v '^tests/')
  timeout 600 aider "${AOPT[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q ${TF[*]} ${KG[*]}" --message-file "$W/fixkg.txt" "${RO[@]}" "${CODE0[@]}" "${ED[@]}" || echo "aider rc=$?"
  rm -rf .aider* 2>/dev/null; find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
  python -m pytest -x -q -p no:cacheprovider "${TF[@]}" "${KG[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 5 "$W/after.txt"
  [ $rc -eq 0 ] || echo "sig=card:breaks_keep_green rc=$rc"
}

# old_tests карточки: старые тесты вне tests/verify, которые правка обязана переписать (поле meta.json old_tests = [{path, how}]).
# Существующие файлы - Aider на правку (CODE0), список путей - воротам diff_gate (--old-tests, fast_tests.sh) и откатам mini; текст «как менять» уже в task_code.txt (card2task.py).
old_tests_prepare() {
  : > "$W/old_tests.lst"
  python3 -I -c 'import json,sys;print(chr(10).join(o["path"] for o in (json.load(open(sys.argv[1])).get("old_tests") or [])))' "$W/meta.json" 2>/dev/null | grep . > "$W/old_tests.lst"
  [ -s "$W/old_tests.lst" ] || return 0
  local f; while IFS= read -r f; do f=${f//[[:cntrl:]]/}; [ -f "$f" ] || { echo "old_tests: нет файла $f"; continue; }; case " ${CODE0[*]} " in *" $f "*) ;; *) CODE0+=("$f");; esac; done < "$W/old_tests.lst"
  echo "old_tests: Aider правит: $(tr '
' ' ' < "$W/old_tests.lst")"
}

# путь разрешён к коммиту (маски allowed-files воркера; одно место вместо двух копий case в md)
# существующий тест вне tests/verify (tests/test_*.py, tests/registry/*) - только из old_tests карточки ($W/old_tests.lst), новые файлы тестов свободны
in_allowed() { case "$1" in echo_sync/*|scripts/*|tools/*|nodes/*|artifacts/*|cloud_context/*) return 0;;
  tests/test_*.py|tests/registry/*) git cat-file -e "HEAD:$1" 2>/dev/null && ! grep -qxF "$1" "$W/old_tests.lst" 2>/dev/null && return 1; return 0;;
  tests/verify/*) git cat-file -e "HEAD:$1" 2>/dev/null && return 1; return 0;; */*) return 1;; *.py|*.md|*.json) return 0;; *) return 1;; esac; }
