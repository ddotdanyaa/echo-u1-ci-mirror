# Быстрые тесты проекта у исполнителя ECHO и в воротах очереди (queue-fast-gate.yml). Читается из main при каждом запуске
# (source), поэтому правка этого файла не требует пересборки lock.
# Зачем: замер 06.12 07:00 UTC - красные пачки Trunk падали на тестах < 1 с из чужих файлов; за 4 ч Trunk выкинул за тесты
# 8 PR из 34 проверенных, пачка из 8 почти всегда делилась. Быстрые = все тесты, кроме идущих >= 1 с по длительностям
# готового pytest-split (.echo/test_durations), и g3/roads (у них свои машины в Trunk): 26 405 тестов, 12,4 мин процессора.
# Инструменты готовые: pytest @файл (pytest 8.2+), pytest-xdist, git worktree, comm, Aider --auto-test.
# Ждёт от шага: W, TF, AOPT, EXTRA, RO, CODE, rc; python в PATH - окружение с pytest-xdist и пакетами .echo/requirements.txt.

# --continue-on-collection-errors: на claude/one есть файлы, которые не собираются (06.12: 4 файла); без флага pytest
# при ошибке сбора не запускает ни одного теста - и проверка была бы «зелёной» вхолостую
PYT=(python -m pytest -q -p no:cacheprovider --continue-on-collection-errors -rfE --timeout=30 -o timeout_func_only=true)

# id теста из строки итога «FAILED <id> - <сообщение>»: в id параметров бывают пробелы ([a b]); порядок - байтовый для comm
ids_of() { python3 -I -c 'import re,sys;[print(m.group(1)) for l in open(sys.argv[1],encoding="utf8",errors="replace") for m in [re.match(r"(?:FAILED|ERROR) (.+?)(?: - .*)?$",l.rstrip())] if m]' "$1" | grep . | LC_ALL=C sort -u; }

# медленные (>= 1 с) и отдельные машины Trunk (g3, roads) - вне быстрого набора
slow_args() { python3 -I -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf8"));print("--ignore=tests/test_g3_matrix.py\n--ignore=tests/test_roads_lock.py");[print("--deselect="+k) for k,v in d.items() if v>=1]' .echo/test_durations > "$W/slow.args" 2>/dev/null; }

fast_run() {
  (cd "$1" && timeout 900 "${PYT[@]}" -n auto --dist worksteal @"$W/slow.args" tests > "$2" 2>&1)
  tail -n 1 "$2"; ids_of "$2" > "$2.ids"
}

# файлы, которые оставил прогон тестов (а не правка модели), - убрать, иначе попадут в PR
tidy() { LC_ALL=C comm -13 <(printf '%s\n' "$1") <(git status --porcelain -uall | LC_ALL=C sort) | cut -c4- | while IFS= read -r f; do git checkout -q -- "$f" 2>/dev/null || rm -f -- "$f"; done; }

# база - чистый claude/one в git worktree; идёт фоном, пока Aider ждёт ответ модели (машина в это время простаивает)
fast_start() {
  PB=; slow_args
  [ -s "$W/slow.args" ] && git worktree add -q --detach "$W/base" HEAD && { fast_run "$W/base" "$W/fast0.txt" > "$W/fast0.tail" & PB=$!; }
  echo "быстрые тесты: база запущена фоном (${PB:-нет}), исключено медленных: $(grep -c . "$W/slow.args" 2>/dev/null)"
}

# правка не должна ломать быстрые тесты: новые красные = после правки минус база; повтор отсеивает нестабильные;
# исправление - один круг того же Aider со штатным --auto-test по этим тестам. Предел задания 45 мин - после 35 мин не начинать.
fast_check() {
  [ -n "${PB:-}" ] && [ "$SECONDS" -lt 2100 ] || { echo "быстрые тесты: пропуск (база ${PB:-нет}, ${SECONDS} c)"; return 0; }
  local st0 n
  st0=$(git status --porcelain -uall | LC_ALL=C sort); fast_run . "$W/fast1.txt"; wait "$PB"; echo "база: $(cat "$W/fast0.tail")"; tidy "$st0"
  LC_ALL=C comm -13 "$W/fast0.txt.ids" "$W/fast1.txt.ids" > "$W/new.ids"
  if [ -s "$W/new.ids" ]; then
    (cd "$W/base" && timeout 300 "${PYT[@]}" @"$W/new.ids" > "$W/new0.txt" 2>&1)
    timeout 300 "${PYT[@]}" @"$W/new.ids" > "$W/new1.txt" 2>&1; tidy "$st0"
    LC_ALL=C comm -23 <(ids_of "$W/new1.txt") <(ids_of "$W/new0.txt") > "$W/new.ids"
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
