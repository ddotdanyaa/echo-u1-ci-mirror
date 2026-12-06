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
ids_of() { python3 -I -c 'import re,sys;[print(m.group(1)) for l in open(sys.argv[1],encoding="utf8",errors="replace") for m in [re.match(r"(?:FAILED|ERROR) (.+?)(?: - .*)?$",l.rstrip())] if m]' "$1" | grep . | LC_ALL=C sort -u; }

# медленные (>= 1 с) и отдельные машины Trunk (g3, roads) - вне быстрого набора
slow_args() { python3 -I -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf8"));print("--ignore=tests/test_g3_matrix.py\n--ignore=tests/test_roads_lock.py");[print("--deselect="+k) for k,v in d.items() if v>=1]' .echo/test_durations > "$W/slow.args" 2>/dev/null; }

# полный быстрый прогон пишет кэш pytest вне дерева ($W/pc): по нему база прогоняет только упавшие (--lf)
fast_run() {
  (cd "$1" && timeout 900 "${PYB[@]}" -o "cache_dir=$W/pc" -n auto --dist worksteal @"$W/slow.args" tests > "$2" 2>&1)
  tail -n 1 "$2"; ids_of "$2" > "$2.ids"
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

# правка не должна ломать быстрые тесты: новые красные = упавшие после правки и зелёные на базе; повтор после правки
# отсеивает нестабильные; исправление - один круг того же Aider со штатным --auto-test по этим тестам.
# Предел задания 45 мин - после 35 мин не начинать.
fast_check() {
  stub_check || return 0
  [ -n "${PB:-}" ] && [ "$SECONDS" -lt 2100 ] || { echo "быстрые тесты: пропуск (база ${PB:-нет}, ${SECONDS} c)"; return 0; }
  local st0 n
  st0=$(git status --porcelain -uall | LC_ALL=C sort); fast_run . "$W/fast1.txt"; tidy "$st0"
  : > "$W/new.ids"
  if [ -s "$W/fast1.txt.ids" ]; then
    (cd "$W/base" && timeout 600 "${PYB[@]}" -o "cache_dir=$W/pc" --lf --lfnf none -n auto --dist worksteal @"$W/slow.args" tests > "$W/fast0.txt" 2>&1)
    echo "база по упавшим после правки ($(grep -c . "$W/fast1.txt.ids")): $(tail -n 1 "$W/fast0.txt")"
    grep -qE '[0-9]+ (passed|failed|error)' "$W/fast0.txt" || { echo "быстрые тесты: пропуск - база не прогналась"; return 0; }
    LC_ALL=C comm -23 "$W/fast1.txt.ids" <(ids_of "$W/fast0.txt") > "$W/new.ids"
  fi
  if [ -s "$W/new.ids" ]; then
    timeout 300 "${PYT[@]}" @"$W/new.ids" > "$W/new1.txt" 2>&1; tidy "$st0"
    ids_of "$W/new1.txt" > "$W/new.ids"
  fi
  [ -s "$W/new.ids" ] || { echo "быстрые тесты: новых красных нет"; return 0; }
  n=$(wc -l < "$W/new.ids"); echo "card:breaks_fast_tests $n"; head -n 20 "$W/new.ids"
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
