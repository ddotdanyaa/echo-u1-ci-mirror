# Быстрые тесты проекта у исполнителя ECHO и в воротах очереди (queue-fast-gate.yml). Читается из main при каждом запуске
# (source), поэтому правка этого файла не требует пересборки lock.
# Зачем: замер 06.12 07:00 UTC - красные пачки Trunk падали на тестах < 1 с из чужих файлов; за 4 ч Trunk выкинул за тесты
# 8 PR из 34 проверенных, пачка из 8 почти всегда делилась. Быстрые = все тесты, кроме идущих >= 1 с по длительностям
# готового pytest-split (.echo/test_durations), и g3/roads (у них свои машины в Trunk): 26 405 тестов, 12,4 мин процессора.
# Инструменты готовые: pytest @файл (pytest 8.2+), pytest --lf (кэш прошлого прогона), pytest-xdist, git worktree, comm,
# Aider --auto-test.
# Ждёт от шага: W, TF, AOPT, EXTRA, RO, CODE, rc; python в PATH - окружение с pytest-xdist и пакетами .echo/requirements.txt.

# --continue-on-collection-errors: на claude/one есть файлы, которые не собираются (06.12: 4 файла); без флага pytest
# при ошибке сбора не запускает ни одного теста - и проверка была бы «зелёной» вхолостую
PYB=(python -m pytest -q --continue-on-collection-errors -rfE --timeout=30 -o timeout_func_only=true)
PYT=("${PYB[@]}" -p no:cacheprovider)

# id теста из строки итога «FAILED <id> - <сообщение>»: в id параметров бывают пробелы ([a b]); порядок - байтовый для comm
# fac-199: только строки сводки pytest «FAILED|ERROR <путь>.py[::тест] [- сообщение]»; строка журнала «ERROR    asyncio:base_events.py:1833 ...» (после ERROR пробелы
# и имя логгера, а не путь к .py) id не даёт. Замер 09.12 (13 событий breaks_fast_tests): в 3 из них такие строки шли как «id» (3680 у U94.6) и уходили mini как имена тестов
ids_of() { python3 -I -c 'import re,sys;[print(m.group(1)) for l in open(sys.argv[1],encoding="utf8",errors="replace") for m in [re.match(r"(?:FAILED|ERROR) ([^\s:]+\.py(?:::.*?)?)(?: - .*)?$",l.rstrip())] if m]' "$1" | grep . | LC_ALL=C sort -u; }

# медленные (>= 1 с) и отдельные машины Trunk (g3, roads) - вне быстрого набора.
# fac-199: один список для --ignore и для фильтра соседей: файл, названный в аргументах pytest явно (@aff.lst), --ignore обходит; g3_matrix попадал в соседи,
# не шёл на базе (там --ignore работает, каталог tests), считался «новым красным», а его повтор без итога шёл 300 с (7 из 13 событий breaks_fast_tests)
OWN_MACHINE_TESTS=(tests/test_g3_matrix.py tests/test_roads_lock.py)
drop_own_machines() { local f=$1; grep -vxFf <(printf '%s\n' "${OWN_MACHINE_TESTS[@]}") "$f" > "$f.own" || true; mv "$f.own" "$f"; }
slow_args() { python3 -I -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf8"));[print("--ignore="+a) for a in sys.argv[2:]];[print("--deselect="+k) for k,v in d.items() if v>=1]' .echo/test_durations "${OWN_MACHINE_TESTS[@]}" > "$W/slow.args" 2>/dev/null; }

# полный быстрый прогон пишет кэш pytest вне дерева ($W/pc): по нему база прогоняет только упавшие (--lf)
# срок - штатный --session-timeout готового pytest-timeout (2.4.0 в .echo/requirements.txt): pytest с xdist сам останавливается
# между тестами и печатает итог с упавшими (проба 07.12: «2 failed, 4 passed», Interrupted: session-timeout); внешний timeout -
# только страховка от зависшей фикстуры. 07.12 ROW-E08.1.v1: 510 файлов соседей не уложились в 900 с, timeout оборвал pytest
# без итога, упавших 0 - и правка ушла в PR 428 как «новых красных нет»
fast_run() {
  (cd "$1" && timeout 960 "${PYB[@]}" --session-timeout=840 -o "cache_dir=$W/pc" -n auto --dist worksteal @"$W/slow.args" "${3:-tests}" > "$2" 2>&1)
  tail -n 1 "$2"; ids_of "$2" > "$2.ids"
  grep -q 'session-timeout' "$2" && echo "быстрые тесты: срок сессии 840 с вышел - в разбор идут упавшие до остановки ($(grep -c . "$2.ids")), остальное проверяет Trunk"
  grep -qE '[0-9]+ (passed|failed|error)' "$2" || echo "быстрые тесты: прогон без итога pytest (оборван страховочным timeout) - проверку делает только Trunk"
}

# файлы, которые оставил прогон тестов (а не правка модели), - убрать, иначе попадут в PR
tidy() { LC_ALL=C comm -13 <(printf '%s\n' "$1") <(git status --porcelain -uall | LC_ALL=C sort) | cut -c4- | while IFS= read -r f; do git checkout -q -- "$f" 2>/dev/null || rm -f -- "$f"; done; }

# база - чистый claude/one в git worktree; на ней идут только тесты, упавшие после правки (pytest --lf по кэшу прогона
# правки). 06.12 08:39-08:49 полный прогон базы фоном делил 4 ядра с прогоном правки: оба шли по ~9 мин, модель - 25 с
fast_start() {
  PB=; slow_args
  [ -s "$W/slow.args" ] && git worktree add -q --detach "$W/base" HEAD && PB=worktree
  python -m pip install -q --disable-pip-version-check vulture > "$W/vulture_pip.txt" 2>&1 & VPID=$!
  echo "быстрые тесты: база ${PB:-нет}, исключено медленных: $(grep -c . "$W/slow.args" 2>/dev/null)"
}

# ворота заглушек (проверка приёмки 06.12, U1/05_WORK/ACCEPT_CHECK_0612.md: в 9 из 9 строк станок влил код, который продукт
# не вызывает, повторные объявления функций и подгонку под имя теста). Готовые инструменты: vulture (неиспользуемый код;
# тесты не в счёт - код, который зовут только тесты, тоже находка), ruff F811 (повторное объявление) и TID251 (код продукта
# не смотрит, кто его вызвал). Считаются только новые находки: те же проверки на базе вычитаются, номера строк не сравниваются.
# _rule_* вызываются по имени (cm_kind.py: getattr(self,'_rule_'+name)) - vulture их не видит, поэтому в исключениях.
BANNED='{"sys._getframe" = {msg = "код продукта не смотрит, кто его вызвал"}, "inspect.stack" = {msg = "код продукта не смотрит, кто его вызвал"}, "inspect.currentframe" = {msg = "код продукта не смотрит, кто его вызвал"}}'
prod_py() { git ls-files -co --exclude-standard -- '*.py' | grep -v -E '(^|/)tests?/|(^|/)test_[^/]*\.py$|(^|/)conftest\.py$|^\.aider'; }
stub_find() {
  (cd "$1" && prod_py > "$W/prod.lst" && {
     xargs -r -d '\n' python -m vulture --min-confidence 60 --ignore-names '_rule_*' < "$W/prod.lst" 2>/dev/null | sed -E 's/:[0-9]+: /: /; s/ \([0-9]+% confidence\)$//'
     xargs -r -d '\n' python -m ruff check --no-cache --output-format concise --select F811,TID251 --config "lint.flake8-tidy-imports.banned-api = $BANNED" < "$W/prod.lst" 2>/dev/null | grep -E ': (F811|TID251) ' | sed -E 's/:[0-9]+:[0-9]+: /: /; s/line [0-9]+/line N/'
  }) | LC_ALL=C sort -u
}
stub_check() {
  [ -n "${PB:-}" ] || { echo "заглушки: пропуск (базы нет)"; return 0; }
  wait "${VPID:-0}" 2>/dev/null; python -m vulture --version > /dev/null 2>&1 || { echo "заглушки: пропуск (vulture не встал)"; tail -n 3 "$W/vulture_pip.txt"; return 0; }
  local st0
  stub_find "$W/base" > "$W/stub0.txt"; stub_find . > "$W/stub1.txt"
  LC_ALL=C comm -13 "$W/stub0.txt" "$W/stub1.txt" > "$W/stubnew.txt"
  [ -s "$W/stubnew.txt" ] || { echo "заглушки: новых нет (база $(grep -c . "$W/stub0.txt"), правка $(grep -c . "$W/stub1.txt"))"; return 0; }
  echo "card:stub_code $(grep -c . "$W/stubnew.txt")"; head -n 20 "$W/stubnew.txt"
  [ "$SECONDS" -lt 2400 ] || { echo "card:stub_code_no_time"; rc=10; return 1; }
  { echo "Проверка нашла в твоей правке код-заглушку:"; head -n 30 "$W/stubnew.txt"
    echo "unused - этот код вызывают только тесты, продукт его не использует. Подключи его там, где продукт принимает решение"
    echo "(ControlledMedia, хост, движок), или удали, если он не нужен. F811 - функция объявлена второй раз: оставь одну."
    echo "TID251 - код продукта не должен смотреть, кто его вызвал. Тест карточки должен остаться зелёным; тесты и conftest.py не меняй."; } > "$W/fixstub.txt"
  printf '%s\n' "${TF[@]}" > "$W/tf.ids"
  mapfile -t ED < <(git status --porcelain -uall | cut -c4- | grep -E '\.py$' | grep -v -E '(^|/)tests?/')
  timeout 600 aider "${AOPT[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q -p no:cacheprovider --continue-on-collection-errors @$W/tf.ids" --message-file "$W/fixstub.txt" "${RO[@]}" "${CODE[@]}" "${ED[@]}" || echo "aider rc=$?"
  rm -rf .aider* 2>/dev/null; st0=$(git status --porcelain -uall | LC_ALL=C sort)
  timeout 300 "${PYT[@]}" @"$W/tf.ids" > "$W/tfafter.txt" 2>&1 || { echo "card:stub_fix_broke_card_test"; tail -n 5 "$W/tfafter.txt"; tidy "$st0"; rc=10; return 1; }
  tidy "$st0"
  stub_find . > "$W/stub2.txt"; LC_ALL=C comm -13 "$W/stub0.txt" "$W/stub2.txt" > "$W/stubnew.txt"
  [ -s "$W/stubnew.txt" ] || { echo "заглушки: исправлено"; return 0; }
  echo "card:stub_code_after_fix $(grep -c . "$W/stubnew.txt")"; head -n 20 "$W/stubnew.txt"; rc=10; return 1
}

# соседи правки (стык 3, разбор E36 06.12: исполнитель гонял все 26 405 быстрых тестов - 548 с против 25 с модели, 20 машин
# стояли под тестами): готовый граф импортов ruff (ruff analyze graph, направление dependents) -> тесты, которые прямо или через
# помощников импортируют изменённые файлы кода. Граф не построился - полный быстрый набор, как раньше; весь набор гонит Trunk.
aff_tests() {
  local srcs g
  srcs=$(find tests -name '*.py' ! -name 'test_*' ! -name 'conftest.py' -printf '%h\n' 2>/dev/null | LC_ALL=C sort -u | sed "s/.*/'&'/" | paste -sd, -)
  git add -A -N 2>/dev/null; git diff --name-only HEAD -- '*.py' | grep -v -E '(^|/)tests?/|(^|/)conftest\.py$' > "$W/changed.lst"; git reset -q 2>/dev/null
  # карта зависимостей (направление по умолчанию); analyze.direction = 'dependents' через --config ruff 0.12.12 не применяет - карта
  # выходит та же «файл -> что он импортирует» (проба graph-probe 47655104022: у helpers_night_memory «зависимые» - его же импорты),
  # и у правки E46 (PR 307) соседей 0 при 40 красных в Trunk; зависимых строит переворот карты ниже
  g=(--config "analyze.detect-string-imports = true" --config "src = ['.'${srcs:+, $srcs}]" .)
  # граф строит ruff 0.17.6 в своей папке: 0.12.12 исполнителя не разрешает импорты помощников тестов по src (проба graph-probe
  # 47655739935: tests/registry/test_fn_2_01.py -> [] на 0.12.12, -> helpers_night_memory, helpers_s6_state на 0.17.6); ruff
  # проверки правки (Aider --lint-cmd, ворота) остаётся прежним; не встал - прежний ruff
  local rg="$W/ruffg/bin/ruff"
  [ -x "$rg" ] || python3 -m pip install -q --disable-pip-version-check --target "$W/ruffg" ruff==0.17.6 > /dev/null 2>&1
  [ -x "$rg" ] || rg=ruff
  { "$rg" analyze graph "${g[@]}" || "$rg" analyze graph --preview "${g[@]}"; } > "$W/graph.json" 2> "$W/graph.err" || return 1
  python3 -I - "$W/graph.json" "$W/changed.lst" > "$W/aff.lst" <<'PY'
import json, os, sys
rel = lambda p: os.path.relpath(p).replace(os.sep, "/") if os.path.isabs(p) else p.replace("\\", "/")
g = {}
for k, v in json.load(open(sys.argv[1], encoding="utf8")).items():
    for x in v: g.setdefault(rel(x), []).append(rel(k))   # импортируемый -> кто его импортирует
# только прямые пользователи правки: тесты, импортирующие изменённый файл сами или через помощников tests/ (E46: тест ->
# helpers -> код). Через другие модули продукта цепочка не идёт - иначе правка центрального модуля тянет 600+ файлов
# (07.12: 637 и 682 файла, 13-19 мин на карточку, 451 тест красный на базе); всё остальное - полный набор Trunk с карантином
seen, todo = set(), [l.strip() for l in open(sys.argv[2], encoding="utf8") if l.strip()]
while todo:
    for d in g.get(todo.pop(), []):
        if d not in seen:
            seen.add(d)
            if d.startswith("tests/"): todo.append(d)
for f in sorted(seen):
    if f.startswith("tests/") and os.path.basename(f).startswith("test_") and f.endswith(".py") and os.path.isfile(f): print(f)
PY
}

# ворота правки (стык 4, план 00.8 «ворота PR»): готовый gate/diff_gate.py ветки factory-gates по закреплённому SHA (PR его не
# меняют): conftest не тронут, тесты только добавляются, без skip/xfail, assert не убраны, секреты, py_compile, ruff F821-F823
GATES_SHA=a785511ec637af9e5d90e4695f00853f07a7f612
diff_gate_check() {
  mkdir -p "$W/fg"
  # файлы verify из factory-gates (тест строки и его кит) правка менять не может: вернуть как были и прогнать тест карточки заново
  local ch=0 q
  while IFS= read -r q; do [ -n "$q" ] || continue
    git show "refs/remotes/origin/factory-gates:verify/$q" > "$W/ov.tmp" 2>/dev/null && ! cmp -s "$W/ov.tmp" "$q" && { cp "$W/ov.tmp" "$q"; ch=1; echo "card:verify_file_edited $q"; }
  done < <(jg overlay 2>/dev/null)
  if [ $ch = 1 ]; then timeout 900 python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1 || { echo "card:verify_restore_red"; tail -n 5 "$W/after.txt"; rc=10; return 1; }; fi
  { git cat-file -e "$GATES_SHA^{commit}" 2>/dev/null || git fetch -q origin "+refs/heads/factory-gates:refs/remotes/origin/factory-gates"; } \
    && git archive "$GATES_SHA" gate tools | tar -x -C "$W/fg" || { echo "ворота правки: пропуск (factory-gates $GATES_SHA не получен)"; return 0; }
  # fac-139: ворота разбирают дифф готовым unidiff (закреплённая версия); не встал - явный отказ одной строкой, а не молчаливый пропуск
  python3 -m pip install -q --disable-pip-version-check --target "$W/fg/py" unidiff==1.0.1 > "$W/unidiff_pip.txt" 2>&1     || { echo "card:diff_gate unidiff_not_installed (pip unidiff==1.0.1: $(tail -n 1 "$W/unidiff_pip.txt" | head -c 200))"; rc=10; return 1; }
  # в дифф ворот - только пути, которые могут попасть в коммит (маски allowed-files исполнителя); байткод и файлы прогона тестов -
  # не правка модели (06.12 12:12 keep_path отбил PORT-U80, PORT-U180 по tests/__pycache__/*.pyc; 12:51 ROW-H31-03.v1 - охранный
  # тест зелёный, отбит по файлу «None» в корне, который оставил прогон тестов)
  local ps=(echo_sync scripts tools nodes artifacts cloud_context tests ':(glob)*.py' ':(glob)*.md' ':(glob)*.json' ':!*__pycache__*' ':!*.pyc')
  # охранный тест строки и его кит из factory-gates (--read у Aider, модель их не правит) - не правка модели: 06.12 12:59 ROW-E87.1.v1
  # отбит no_skip_xfail по условному pytest.skip самого охранного теста
  local i ro=(${RO[@]+"${RO[@]}"}); for ((i=1; i<${#ro[@]}; i+=2)); do ps+=(":!${ro[i]}"); done
  # git add с путём, которого нет в дереве (nodes, artifacts), падает целиком (fatal: pathspec did not match) - добавлять всё, сужать дифф
  git add -A -N -- . ':!*__pycache__*' ':!*.pyc' 2>/dev/null; git diff HEAD -- "${ps[@]}" > "$W/card.diff"; git reset -q 2>/dev/null
  [ -f "$W/old_tests.lst" ] || : > "$W/old_tests.lst"   # старые тесты карточки (поле old_tests): ворота разрешают их правку и удаление, остальные существующие тесты вне tests/verify - отказ tests_scope
  PYTHONPATH="$W/fg/py${PYTHONPATH:+:$PYTHONPATH}" GATE_TOOLS="$W/fg" python3 "$W/fg/gate/diff_gate.py" --diff "$W/card.diff" --base HEAD --require-ruff --old-tests "$W/old_tests.lst" > "$W/gate.txt" 2>&1; local g=$?
  # tests_scope: правка задела существующий тест вне old_tests карточки (08.12, разбор 123 ночных провалов: 11 таких, тест карточки
  # при этом зелёный) - не отказ, а откат этих тестов к базе, повтор теста карточки и ворот (один раз)
  if [ $g -eq 1 ] && grep -q '"rule": "tests_scope"' "$W/gate.txt" && [ -z "${TS_RETRY:-}" ]; then
    TS_RETRY=1; echo "card:diff_gate tests_scope -> откат чужих тестов к базе"
    git diff --name-only HEAD -- tests | grep -E '(^|/)test_[^/]*\.py$' | grep -v '^tests/verify/' | grep -vxFf "$W/old_tests.lst" \
      | while IFS= read -r q; do git checkout -q HEAD -- "$q" 2>/dev/null && echo "card:tests_scope_reverted $q"; done
    timeout 900 python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1 || { echo "card:tests_scope_revert_red"; tail -n 5 "$W/after.txt"; rc=10; return 1; }
    diff_gate_check; return $?
  fi
  if [ $g -eq 1 ]; then echo "card:diff_gate $(head -c 400 "$W/gate.txt")"; rc=10; return 1; fi
  if [ $g -eq 0 ]; then echo "ворота правки: пройдены"; else echo "ворота правки: не запустились (код $g)"; tail -n 3 "$W/gate.txt"; fi
  return 0
}

# fac-205 (круг 4: E7-36.v8 - 222 id повтор 126 с последовательно; U94.6.v9 - 2856 id, повтор rc=4 без итога, всё красное): повтор новых красных идёт параллельно (xdist, как первый прогон);
# rc=4 (pytest не принял список id) - повтор по файлам этих id, в итог берутся только исходные id. 0 - итог pytest есть и $W/new.ids пересчитан, иначе 1 (список прежний)
repeat_new() {
  timeout 600 "${PYT[@]}" -n auto --dist worksteal @"$W/new.ids" > "$W/new1.txt" 2>&1; local r=$?
  if [ $r -eq 4 ]; then cut -d: -f1 "$W/new.ids" | LC_ALL=C sort -u > "$W/new.files"
    mapfile -t _nf < "$W/new.files"; timeout 600 "${PYT[@]}" -n auto --dist worksteal "${_nf[@]}" > "$W/new1.txt" 2>&1; r=$?
    ids_of "$W/new1.txt" | LC_ALL=C comm -12 - <(LC_ALL=C sort -u "$W/new.ids") > "$W/new1.ids"
  else ids_of "$W/new1.txt" > "$W/new1.ids"; fi
  if [ $r -ne 124 ] && grep -qE '[0-9]+ (passed|failed|error)' "$W/new1.txt"; then cp "$W/new1.ids" "$W/new.ids"; return 0; fi
  return 1
}

# правка не должна ломать быстрые тесты: новые красные = упавшие после правки и зелёные на базе; повтор после правки
# отсеивает нестабильные; исправление - один круг того же Aider со штатным --auto-test по этим тестам.
# Предел задания 80 мин (timeout-minutes воркера): детектор - до 50 мин, круг исправления - до 65 мин, позже отказ карточки без PR.
fast_check() {
  diff_gate_check || return 0
  stub_check || return 0
  # Без проверки соседей PR не уходит. 08.12: U35.1 (PR 452) - mini работал до 3090 c, проверка «пропущена по сроку», PR ушёл
  # непроверенным и уронил test_h1_fast_text; Trunk не поймал - тест уже был в карантине (fac-178). Так же E81 (377), U65 (403), E47.2 (396).
  # Срок задания 80 мин: детектор (соседи по графу + база по упавшим) укладывается в остаток после 50 мин; позже - отказ карточки, не PR.
  [ -n "${PB:-}" ] || fail "infra:fast_tests_no_base"
  [ "$SECONDS" -lt 3000 ] || { echo "card:fast_tests_no_time ${SECONDS} c - без проверки соседей PR не уходит"; rc=10; return 0; }
  local st0 n tgt=tests
  if aff_tests; then
    drop_own_machines "$W/aff.lst"
    if [ -s "$W/aff.lst" ]; then tgt="@$W/aff.lst"; echo "быстрые тесты: соседи правки по графу ruff - $(grep -c . "$W/aff.lst") файлов тестов"
    else echo "быстрые тесты: изменённый код не импортирует ни один тест (граф ruff, файлов кода $(grep -c . "$W/changed.lst"))"; return 0; fi
  else echo "быстрые тесты: граф ruff не построен - весь быстрый набор"; tail -n 3 "$W/graph.err"; fi
  st0=$(git status --porcelain -uall | LC_ALL=C sort); fast_run . "$W/fast1.txt" "$tgt"; tidy "$st0"
  : > "$W/new.ids"
  if [ -s "$W/fast1.txt.ids" ]; then
    (cd "$W/base" && timeout 600 "${PYB[@]}" -o "cache_dir=$W/pc" --lf --lfnf none -n auto --dist worksteal @"$W/slow.args" tests > "$W/fast0.txt" 2>&1)
    echo "база по упавшим после правки ($(grep -c . "$W/fast1.txt.ids")): $(tail -n 1 "$W/fast0.txt")"
    grep -qE '[0-9]+ (passed|failed|error)' "$W/fast0.txt" || { echo "быстрые тесты: пропуск - база не прогналась"; return 0; }
    LC_ALL=C comm -23 "$W/fast1.txt.ids" <(ids_of "$W/fast0.txt") > "$W/new.ids"
  fi
  if [ -s "$W/new.ids" ]; then
    repeat_new; r1=$?; tidy "$st0"
    # повтор оборван (timeout 124) или без итога pytest - упавшие остаются новыми красными. 08.12: U230 (PR 486) - 2 новых красных,
    # повтор шёл 300 с, timeout стёр итог, пустой список дал «новых красных нет», PR уронил tests/test_h7.py в пачке Trunk
    [ $r1 -eq 0 ] || echo "быстрые тесты: повтор новых красных без итога pytest - они считаются красными"
  fi
  [ -s "$W/new.ids" ] || { echo "быстрые тесты: новых красных нет"; return 0; }
  n=$(wc -l < "$W/new.ids"); echo "card:breaks_fast_tests $n"; head -n 20 "$W/new.ids"
  [ "$SECONDS" -lt 3900 ] || { echo "card:breaks_fast_tests_no_time ${SECONDS} c - круг исправления не уложится в срок задания"; rc=10; return 0; }
  { echo "Твоя правка ломает другие тесты проекта ($n шт.), до правки они проходили:"; head -n 30 "$W/new.ids"; grep -E '^E  ' "$W/new1.txt" | head -n 30
    echo "Исправь код так, чтобы эти тесты снова проходили, а тест карточки остался зелёным. Тесты и conftest.py не меняй."; } > "$W/fixfast.txt"
  printf '%s\n' "${TF[@]}" >> "$W/new.ids"
  mapfile -t ED < <(git diff --name-only | grep -v '^tests/')
  timeout 600 aider "${AOPT[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q -p no:cacheprovider --continue-on-collection-errors @$W/new.ids" --message-file "$W/fixfast.txt" "${RO[@]}" "${CODE[@]}" "${ED[@]}" || echo "aider rc=$?"
  rm -rf .aider* 2>/dev/null; st0=$(git status --porcelain -uall | LC_ALL=C sort)
  timeout 300 "${PYT[@]}" @"$W/new.ids" > "$W/after.txt" 2>&1; rc=$?; tail -n 5 "$W/after.txt"; tidy "$st0"
  [ $rc -eq 0 ] || { echo "card:breaks_fast_tests_after_fix"; rc=10; }
}

# ворота очереди: PR (refs/pull/N/merge) против его первого родителя. Новые красные = красные в быстром наборе на PR,
# снова красные при повторе и зелёные на родителе (файлы целиком - id параметров на родителе может не быть)
gate_pr() {
  slow_args; fast_run . "$W/fast1.txt"
  [ -s "$W/fast1.txt.ids" ] || { echo "быстрые тесты зелёные"; : > "$W/new.ids"; return 0; }
  timeout 300 "${PYT[@]}" @"$W/fast1.txt.ids" > "$W/a.txt" 2>&1
  git worktree add -q --detach "$W/base" HEAD^1
  cut -d: -f1 "$W/fast1.txt.ids" | LC_ALL=C sort -u | while IFS= read -r f; do [ -e "$W/base/$f" ] && echo "$f"; done > "$W/files.txt"
  : > "$W/b.txt"; [ -s "$W/files.txt" ] && (cd "$W/base" && timeout 600 "${PYT[@]}" -n auto @"$W/slow.args" @"$W/files.txt" > "$W/b.txt" 2>&1)
  LC_ALL=C comm -23 <(ids_of "$W/a.txt") <(ids_of "$W/b.txt") > "$W/new.ids"
  echo "новых красных: $(grep -c . "$W/new.ids")"; head -n 20 "$W/new.ids"
}
