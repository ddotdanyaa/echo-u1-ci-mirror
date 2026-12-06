# Соседи правки для исполнителя gh-aw (ghaw-echo-worker.md, шаг кода): читается из main при каждом запуске, source.
# Отбор - готовый pytest-testmon по данным testmon-base.yml. Нет данных или «задето всё» - прежний tests/registry.
# testmon 2.4.1 никогда не отсеивает тесты, упавшие в прошлом прогоне (pytest_testmon.py: deselected_tests без
# failed_test_names) - в базе их ~600, часть со срезом 120 с, и соседи каждый раз упирались в 480 с (06.12, E77.2.3,
# E78.2.4: 8901 тест, срез). Поэтому из отбора вычитаются тесты, упавшие в базе (таблица test_execution, failed=1),
# и соседи идут по именам тестов, а не целыми файлами.
# Вход: T (папка с venv vt), W (рабочая папка), TMD (папка данных testmon). Выход: REG (команда соседей), NBPY.
# NB_FROM (необязательно): коммит, от которого считать правку, когда она уже в коммитах (trunk-ci: пачка Trunk против
# claude/one). Без него правка - незакоммиченные изменения рабочей копии (исполнитель gh-aw).
NBPY=python
REG=(python -m pytest -q -p no:cacheprovider --timeout=120 -o timeout_func_only=true tests/registry)
nb_f() { grep -oE '^(FAILED|ERROR) [^ ]+' "$1" | sed -E 's/\[.*//' | sort -u; }
reg_run() { "${REG[@]}" > "$1" 2>&1; RR=$?; nb_f "$1" > "$2"; }
# база - только красные после правки (параметры [..] отброшены: в них пробелы), тем же python
reg_ids() { mapfile -t FID < <(sed -E 's/^[A-Z]+ //' "$W/reg1f.txt"); timeout -s INT -k 30 480 "$NBPY" -m pytest -q -p no:cacheprovider --timeout=120 -o timeout_func_only=true "${FID[@]}" > "$1" 2>&1; RR=$?; nb_f "$1" > "$2"; }
pick_nb() {
  local d=${TMD:-/home/runner/testmon}
  [ -s "$d/testmondata" ] && [ -x "$T/vt/bin/python" ] || { echo "testmon: нет данных или vt - соседи tests/registry"; return; }
  mkdir -p "$W/tm"; cp "$d"/testmondata* "$W/tm/"   # с файлами -wal/-shm sqlite, если остались
  # Отбор - по диффу самой карточки: данные testmon сняты на коммите base (ключ кэша testmon-<sha>), а claude/one ушла вперёд
  # на десятки слияний - testmon считал задетым всё, что изменилось с base (06.12 04:30: отобрано 8905 и 16467 тестов, срез 480 с).
  # Дифф карточки (через временный индекс, рабочий индекс не трогается) накладывается на base во временной копии дерева.
  local base=${TMKEY:-} wt="$W/tmwt" here=.; base=${base#testmon-}
  if [ -n "$base" ] && git cat-file -e "$base^{commit}" 2>/dev/null; then
    rm -f "$W/idx"
    if [ -n "${NB_FROM:-}" ]; then git diff --binary "$NB_FROM" HEAD > "$W/card.diff"
    else GIT_INDEX_FILE="$W/idx" git read-tree HEAD && GIT_INDEX_FILE="$W/idx" git add -A . && GIT_INDEX_FILE="$W/idx" git diff --cached --binary HEAD > "$W/card.diff"; fi
    git worktree remove --force "$wt" 2>/dev/null; rm -rf "$wt"
    if git worktree add -q --detach "$wt" "$base" 2>/dev/null && git -C "$wt" apply --whitespace=nowarn "$W/card.diff" 2>"$W/apply.txt"; then here="$wt"
    else echo "testmon: дифф карточки не лёг на ${base:0:8} ($(head -c 120 "$W/apply.txt")) - отбор по текущему дереву"; fi
  fi
  (cd "$here" && TESTMON_DATAFILE="$W/tm/testmondata" timeout 300 "$T/vt/bin/python" -m pytest --testmon --testmon-nocollect --collect-only -q -p no:cacheprovider \
    tests --ignore=tests/test_roads_lock.py --ignore=tests/test_g3_matrix.py) > "$W/tm.txt" 2>&1
  [ "$here" = . ] || { echo "testmon: отбор по диффу карточки на ${base:0:8}"; git worktree remove --force "$wt" 2>/dev/null; }
  if grep -qE "packages installed in your Python environment have been changed|new DB" "$W/tm.txt"; then
    echo "testmon: $(grep -m1 -oE 'packages installed[^.]*|new DB' "$W/tm.txt") - соседи tests/registry"; return; fi
  grep -E '^tests/[^ ]+::' "$W/tm.txt" | sort -u > "$W/sel.txt"
  python3 -I -c "import sqlite3,sys; [print(r[0]) for r in sqlite3.connect(sys.argv[1]).execute('select distinct test_name from test_execution where failed=1')]" "$W/tm/testmondata" 2>/dev/null | sed 's/[[:cntrl:]]*$//' | sort -u > "$W/fail0.txt"
  cut -d: -f1 "$W/sel.txt" | sort -u | while read -r f; do git cat-file -e "HEAD:$f" 2>/dev/null && echo "$f::"; done > "$W/okf.txt"
  comm -23 "$W/sel.txt" "$W/fail0.txt" | grep -F -f "$W/okf.txt" > "$W/nb.txt"
  # тесты, добавленные слияниями после base, testmon не знает - целиком (кроме roads и g3, как выше)
  [ "$here" = . ] || git diff --name-only --diff-filter=A "$base" HEAD -- 'tests/*.py' | grep -E '/test_[^/]*\.py$' | grep -vE 'test_roads_lock|test_g3_matrix' >> "$W/nb.txt"
  # новый модуль пакета testmon не видит (06.12: PR 118 voice_owner.py - пачка Trunk красная на test_u20_timer_policy)
  local newmod
  if [ -n "${NB_FROM:-}" ]; then newmod=$(git diff --name-only --diff-filter=A "$NB_FROM" HEAD -- echo_sync || true)
  else newmod=$(git status --porcelain -- echo_sync | grep -E '^(\?\?|A )' || true); fi
  [ -n "$newmod" ] && git grep -lE 'unscanned_modules|walk_packages|iter_modules|rglob\(|os\.walk' -- 'tests/test_*.py' | grep -vE 'test_roads_lock|test_g3_matrix' >> "$W/nb.txt"
  sort -u -o "$W/nb.txt" "$W/nb.txt"
  echo "testmon: $(grep -m1 -oE 'changed files: .{0,160}' "$W/tm.txt"); отобрано $(wc -l < "$W/sel.txt"), упавших в базе $(wc -l < "$W/fail0.txt"), к прогону $(wc -l < "$W/nb.txt")"
  NBPY="$T/vt/bin/python"
  if [ -s "$W/nb.txt" ]; then REG=(timeout -s INT -k 30 480 "$NBPY" -m pytest -q -p no:cacheprovider -n auto --timeout=120 -o timeout_func_only=true "@$W/nb.txt")
  else REG=(true); fi
}
