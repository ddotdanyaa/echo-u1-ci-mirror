---
name: GHAW Echo Worker
description: Worker очереди gh-aw для claude/one - ступень 0 (patch без модели), ступень 1 готовые LiteLLM proxy + Aider, PR на claude/one пишет скрипт без модели
on:
  workflow_dispatch:
permissions:
  contents: read
environment: agents
engine:
  id: gemini
  model: gemini-3.1-flash-lite
  command: /tmp/gh-aw/agent/harness.sh
checkout:
  ref: claude/one
  fetch-depth: 0
network:
  allowed: [defaults, generativelanguage.googleapis.com]
tools:
  work-queue:
    worker: true
    require-assignment: true
safe-outputs:
  threat-detection: false
  create-pull-request:
    base-branch: claude/one
    draft: false
    protected-files: blocked
    fallback-as-issue: false
    max-patch-files: 20
    # allowed-files (gh-aw, исключающий список): правка модели меняет только код продукта и свой тест карточки.
    # Общие тесты, tests/conftest.py и помощники тестов закрыты: тест карточки нельзя пройти правкой чужого теста
    # (PR 80 дописал в conftest autouse-заготовку, которая создавала файл перед каждым тестом).
    allowed-files:
      - echo_sync/**
      - scripts/**
      - tools/**
      - nodes/**
      - artifacts/**
      - cloud_context/**
      - tests/test_card_*.py
      - '*.py'
      - '*.md'
      - '*.json'
    labels: [trunk-merge-queue-submit]
    github-token: ${{ secrets.GH_AW_GITHUB_TOKEN }}
pre-agent-steps:
  - name: Stage 0 - apply card patch without a model
    id: stage0
    env:
      GH_AW_ACTIONS_DIR: ${{ runner.temp }}/gh-aw/actions
      GH_AW_WORK_QUEUE_ENABLED: "true"
    run: |
      set -euo pipefail
      node <<'JS'
      const fs = require("node:fs"), path = require("node:path"), cp = require("node:child_process");
      const { readClaimScopeContext } = require(path.join(process.env.GH_AW_ACTIONS_DIR, "work_queue_claim_scope.cjs"));
      const a = readClaimScopeContext().assignment;
      const w = a.claims[0].work;
      fs.mkdirSync("/tmp/gh-aw/agent", { recursive: true });
      const sh = c => cp.execSync(c, { stdio: "inherit" });
      const card0 = w.card || { card_id: w.card_id, title: w.title, description: w.description || w.title, testStrategy: w.test_strategy || "" };
      const card = Object.assign({}, card0, { card_id: w.card_id, title: w.title, target: "claude/one" });
      fs.writeFileSync("/tmp/gh-aw/agent/card.json", JSON.stringify({ claim_handle: a.claims[0].handle, card_id: w.card_id, title: w.title, order: w.order || 0 }));
      let patch = "";
      if (w.patch_b64) patch = Buffer.from(w.patch_b64, "base64").toString("utf8");
      else if (w.patch_path) { try { sh("git fetch -q origin factory-gates"); patch = cp.execSync(`git show FETCH_HEAD:${w.patch_path}`, { maxBuffer: 64 << 20 }).toString("utf8"); } catch (e) { patch = ""; } }
      let ok = false;
      if (patch) {
        fs.writeFileSync("/tmp/card.patch", patch);
        try { sh(`git checkout -q -b ghaw/${w.card_id}`); sh("git apply --index --3way /tmp/card.patch");
          sh(`git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "${w.card_id}: ${w.title.replace(/"/g, "")}"`); ok = true; } catch (e) { sh("git reset -q --hard HEAD"); sh("git checkout -q -"); }
      }
      const base = cp.execSync("git rev-parse HEAD").toString().trim();
      const o = process.env.GITHUB_OUTPUT;
      fs.appendFileSync(o, `need_aider=${ok ? "" : "1"}\nbase_sha=${base}\ncard=${JSON.stringify(card)}\n`);
      fs.appendFileSync(o, `hint<<GHAW_EOF\n${patch}\nGHAW_EOF\n`);
      JS
  - name: Python 3.12 для aider-chat (на образе раннера python3 новее 3.12, aider 0.86.2 его не ставится)
    uses: actions/setup-python@v5
    with:
      python-version: '3.12'
  - name: данные готового pytest-testmon по claude/one (пишет testmon-base.yml) - для отбора соседей правки
    if: steps.stage0.outputs.need_aider == '1'
    uses: actions/cache/restore@v4
    with:
      path: /home/runner/testmon
      key: testmon-latest
      restore-keys: testmon-
  - name: Stage 1 - готовые LiteLLM proxy + Aider (только когда ступень 0 не применила патч)
    id: aider
    if: steps.stage0.outputs.need_aider == '1'
    env:
      GIGACHAT_API_KEY: ${{ secrets.GIGACHAT_API_KEY }}
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GEMINI_API_KEY_2: ${{ secrets.GEMINI_API_KEY_2 }}
      OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
      COHERE_API_KEY: ${{ secrets.COHERE_API_KEY }}
      CARD_JSON: ${{ steps.stage0.outputs.card }}
      HINT_PATCH: ${{ steps.stage0.outputs.hint }}
    run: |
      set +e; set -uo pipefail   # шелл раннера запускает bash -e: красный pytest не должен убивать шаг
      T="${RUNNER_TEMP:-/tmp}"; W=/tmp/ghaw-w; mkdir -p "$W" /tmp/aider
      fail() { echo "::warning::$1"; echo "status=failed" >> "$GITHUB_OUTPUT"; python3 -I -c 'import json;p="/tmp/gh-aw/agent/card.json";c=json.load(open(p));c["failed"]=True;json.dump(c,open(p,"w"))'; exit 0; }
      git fetch -q origin main
      git show FETCH_HEAD:.github/litellm/config.yaml > "$W/litellm.yaml"
      git show FETCH_HEAD:.github/ghaw/card2task.py > "$W/card2task.py"
      python3 -m venv "$T/vl"; python3 -m venv "$T/va"
      "$T/vl/bin/pip" install -q --disable-pip-version-check "litellm[proxy]==1.112.2" & p1=$!
      "$T/va/bin/pip" install -q --disable-pip-version-check "aider-chat==0.86.2" "pytest==9.1.1" "ruff==0.12.12" & p2=$!
      python3 -m venv "$T/vt"
      "$T/vt/bin/pip" install -q --disable-pip-version-check -r .echo/requirements.txt pytest-xdist==3.8.0 pytest-testmon==2.4.1 & p3=$!
      wait $p1 && wait $p2 || fail "pip install failed"
      wait $p3 || echo "::warning::окружение соседей vt не поставилось - соседи по tests/registry"
      [ -f .echo/requirements.txt ] && "$T/va/bin/pip" install -q --disable-pip-version-check -r .echo/requirements.txt
      export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 16)"; echo "::add-mask::$LITELLM_MASTER_KEY"
      LITELLM_LOG=INFO nohup "$T/vl/bin/litellm" --config "$W/litellm.yaml" --host 127.0.0.1 --port 4000 > "$T/litellm.log" 2>&1 &
      for i in $(seq 1 60); do curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1 && { echo "litellm готов за $i c"; break; }; sleep 1; done
      export PYTHONDONTWRITEBYTECODE=1
      export PATH="$T/va/bin:$PATH" OPENAI_API_KEY="$LITELLM_MASTER_KEY" OPENAI_API_BASE=http://127.0.0.1:4000/v1
      # карточка -> тексты задач и файлы теста (готовый card2task.py, как есть)
      printf '%s' "$CARD_JSON" > "$W/card.json"; printf '%s' "$HINT_PATCH" > "$W/hint.patch"
      python3 -I "$W/card2task.py" --card "$W/card.json" --tree . --hint "$W/hint.patch" --task-test "$W/task_test.txt" --task-code "$W/task_code.txt" --meta "$W/meta.json" || fail card:bad_card
      jg() { python3 -I -c 'import json,sys;v=json.load(open(sys.argv[1]))[sys.argv[2]];print(v if isinstance(v,str) else chr(10).join(v))' "$W/meta.json" "$1"; }
      STATUS=; MODE=$(jg mode); TEST_PATH=$(jg test_path); mapfile -t TF < <(jg test_files | grep .); mapfile -t CODE < <(jg code_files | grep .)
      [ "$MODE" = card ] && TF=("$TEST_PATH")
      [ ${#TF[@]} -eq 0 ] && { echo "card:no_tests"; echo "status=failed" >> "$GITHUB_OUTPUT"; STATUS=failed; }
      ID=$(jg id)
      # тесты из подсказки (новые файлы тестов патча-подсказки)
      if [ -s "$W/hint.patch" ] && [ "$MODE" = patch ]; then
        inc=(); for f in $(jg test_files_added); do inc+=("--include=$f"); done
        [ ${#inc[@]} -gt 0 ] && git apply "${inc[@]}" "$W/hint.patch" || true
      fi
      # тесты режима patch могли не приехать (патч-подсказка не лёг на новую базу, замер 05.12: 7 из 28 неудач - pytest rc=4
      # «file not found»): тогда это карточка без готового теста - тот же card2task без подсказки даёт режим card
      if [ "$MODE" = patch ] && [ -z "$STATUS" ]; then
        miss=0; for f in "${TF[@]}"; do [ -e "${f%%::*}" ] || miss=1; done
        if [ $miss = 1 ]; then
          echo "patch:tests_missing -> card"; : > "$W/nohint"
          python3 -I "$W/card2task.py" --card "$W/card.json" --tree . --hint "$W/nohint" --task-test "$W/task_test.txt" --task-code "$W/task_code.txt" --meta "$W/meta.json" || fail card:bad_card
          MODE=$(jg mode); TEST_PATH=$(jg test_path); mapfile -t TF < <(jg test_files | grep .); mapfile -t CODE < <(jg code_files | grep .)
          [ "$MODE" = card ] && TF=("$TEST_PATH")
        fi
      fi
      AOPT=(--model openai/coder --weak-model openai/fast --edit-format diff --no-show-model-warnings --yes-always --no-auto-commits --no-show-release-notes
            --no-dirty-commits --no-gitignore --no-analytics --no-check-update --no-stream --no-pretty --no-suggest-shell-commands --no-detect-urls --timeout 300
            --max-chat-history-tokens 128000 --input-history-file /tmp/aider/input.history --chat-history-file /tmp/aider/chat.history.md --llm-history-file /tmp/aider/llm.history)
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
        else
          EXTRA=(--map-tokens 0); [ ${#CODE[@]} -eq 0 ] && EXTRA=(--map-tokens 2048)
          RO=(); for f in "${TF[@]}"; do RO+=(--read "$f"); done
          # модули echo_sync, которые импортирует тест, - файлы правки (живой журнал 06.12 03:45: шаг кода получал только тест,
          # модель просила «добавьте echo_sync/journal.py, controlled_media.py»). Нет файла модуля - Aider создаёт его сам.
          mapfile -t TIMP < <(python3 -I -c 'if 1:
          import ast,os,sys
          out=[]
          def add(p):
              if p not in out: out.append(p)
          for t in sys.argv[1:]:
              try: tree=ast.parse(open(t,encoding="utf8").read())
              except Exception: continue
              for n in ast.walk(tree):
                  mods=[a.name for a in n.names] if isinstance(n,ast.Import) else ([n.module] if isinstance(n,ast.ImportFrom) and n.module and not n.level else [])
                  subs=[n.module+"."+a.name for a in n.names] if isinstance(n,ast.ImportFrom) and n.module and not n.level else []
                  for m in mods+subs:
                      if m.split(".")[0]!="echo_sync": continue
                      p=m.replace(".","/")
                      if os.path.isfile(p+".py"): add(p+".py")
                      elif os.path.isfile(p+"/__init__.py"): add(p+"/__init__.py")
                      elif os.path.isdir(os.path.dirname(p)) and not os.path.isdir(p) and (m in mods or m.split(".")[-1].islower()): add(p+".py")
          print(chr(10).join(out))' "${TF[@]}" 2>/dev/null)
          for f in "${TIMP[@]}"; do f=${f//[[:cntrl:]]/}; [ -n "$f" ] || continue; case " ${CODE[*]} " in *" $f "*) ;; *) CODE+=("$f");; esac; done
          echo "файлы правки: ${CODE[*]:-нет} (из импортов теста ${#TIMP[@]})"
          # тесты поведения (tests/registry: 523 теста, 1,6 мин по .echo/test_durations): правка не должна делать их красными.
          # 05.12 19:30-20:00 UTC пачку Trunk (PR 71/74/75/78) сделали красной tests/registry/test_fn_2_*, деление заняло 12 из 20 машин.
          REG=(python -m pytest -q -p no:cacheprovider --timeout=120 -o timeout_func_only=true tests/registry)
          # Соседи правки - готовый pytest-testmon (данные testmon-base.yml по claude/one): тесты, которые задевает дифф.
          # Замер 06.12: 5 из 5 красных пачек Trunk сломаны самими PR в тестах вне tests/registry (test_w5_flow, test_w14_package,
          # test_h31_tail, test_card_row_e88_3), каждая пачка - деление на 19 машин. Без данных, при «задето всё» (другой набор пакетов,
          # новая база) или без окружения vt - прежний tests/registry. Новые файлы тестов (их нет в HEAD) не берутся: на базе их нет.
          pick_nb() {
            local d=${TMD:-/home/runner/testmon}
            [ -s "$d/testmondata" ] && [ -x "$T/vt/bin/python" ] || { echo "testmon: нет данных или vt - соседи tests/registry"; return; }
            mkdir -p "$W/tm"; cp "$d"/testmondata* "$W/tm/"   # с файлами -wal/-shm sqlite, если остались
            TESTMON_DATAFILE="$W/tm/testmondata" timeout 300 "$T/vt/bin/python" -m pytest --testmon --testmon-nocollect --collect-only -q -p no:cacheprovider               tests --ignore=tests/test_roads_lock.py --ignore=tests/test_g3_matrix.py > "$W/tm.txt" 2>&1
            if grep -qE "packages installed in your Python environment have been changed|new DB" "$W/tm.txt"; then
              echo "testmon: $(grep -m1 -oE 'packages installed[^.]*|new DB' "$W/tm.txt") - соседи tests/registry"; return; fi
            mapfile -t TMF < <(grep -oE '^tests/[^:]+\.py' "$W/tm.txt" | sort -u | while read -r f; do git cat-file -e "HEAD:$f" 2>/dev/null && echo "$f"; done)
            echo "testmon: $(grep -m1 -oE 'changed files: .{0,160}' "$W/tm.txt"); тестов $(grep -cE '^tests/' "$W/tm.txt"), файлов ${#TMF[@]}"
            [ ${#TMF[@]} -gt 0 ] && REG=(timeout 480 "$T/vt/bin/python" -m pytest -q -p no:cacheprovider -n auto --timeout=120 -o timeout_func_only=true "${TMF[@]}")
          }
          # База для сравнения (сбор всех тестов и tests/registry) считается только когда тест карточки уже зелёный и после правки
          # есть ошибки: замер 06.12 - базовый прогон шёл до Aider в каждой карточке (2,7 из ~6,5 мин шага), а 16 из 18 карточек
          # до сравнения не доходили, 20 машин заняты. База = дерево до правки через готовый git stash (машина раннера одноразовая).
          on_base() { if [ -z "$(git status --porcelain)" ]; then "$@"; return; fi
            git stash push -q -u || { echo "card:stash_failed"; return 1; }; "$@"; git stash pop -q || echo "card:stash_pop_failed"; }
          col_run() { python -m pytest --collect-only -q -p no:cacheprovider tests > "$1" 2>&1; }
          reg_run() { "${REG[@]}" > "$1" 2>&1; RR=$?; grep -oE '^(FAILED|ERROR) [^ ]+' "$1" | sort -u > "$2"; }
          : > "$W/reg0f.txt"
          timeout 1200 aider "${AOPT[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q ${TF[*]}" \
            --auto-lint --lint-cmd "python: ruff check --select F821,F822,F823" --message-file "$W/task_code.txt" "${RO[@]}" "${CODE[@]}" || echo "aider rc=$?"
          rm -rf .aider* 2>/dev/null; find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
          python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 15 "$W/after.txt"
          # правка не должна ломать сбор чужих тестов (05.12: пачка Trunk с PR 71 упала в 17 частях из-за ImportError при сборе;
          # Trunk делил её тремя полными прогонами по 19 машин). Ошибок сбора стало больше - один ход Aider на починку, иначе отказ.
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
          # правка не должна ломать соседнее поведение: новые красные в tests/registry против базы - один ход Aider на починку, иначе отказ
          if [ $rc -eq 0 ]; then
            pick_nb; t_nb=$(date +%s)
            reg_run "$W/reg1.txt" "$W/reg1f.txt"; echo "соседи после правки: $(tail -n 1 "$W/reg1.txt" | cut -c1-120) за $(( $(date +%s) - t_nb )) c"
            # предел 480 c на прогон (срок задания 30 мин): соседи не досчитаны - их проверит Trunk, как до testmon
            [ "$RR" = 124 ] && { echo "card:neighbors_timeout"; : > "$W/reg1f.txt"; }
            if [ -s "$W/reg1f.txt" ]; then on_base reg_run "$W/reg0.txt" "$W/reg0f.txt"
              [ "$RR" = 124 ] && { echo "card:neighbors_base_timeout"; cp "$W/reg1f.txt" "$W/reg0f.txt"; }; fi
            NEWR=$(comm -13 "$W/reg0f.txt" "$W/reg1f.txt")
            if [ -n "$NEWR" ]; then
              echo "card:breaks_neighbors $(echo "$NEWR" | wc -l)"; echo "$NEWR" | head -10
              { echo "Твоя правка ломает соседние тесты поведения (до правки они были зелёными):"; echo "$NEWR" | head -20
                grep -E '^E  |Error|assert' "$W/reg1.txt" | head -40
                echo "Исправь код так, чтобы эти тесты снова прошли, а тест карточки остался зелёным. Тесты и conftest.py не меняй."; } > "$W/fixreg.txt"
              mapfile -t ED < <(git diff --name-only | grep -v '^tests/')
              timeout 600 aider "${AOPT[@]}" "${EXTRA[@]}" --auto-test --test-cmd "python -m pytest -x -q ${TF[*]}" --message-file "$W/fixreg.txt" "${RO[@]}" "${CODE[@]}" "${ED[@]}" || echo "aider rc=$?"
              rm -rf .aider* 2>/dev/null
              python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 5 "$W/after.txt"
              reg_run "$W/reg1.txt" "$W/reg1f.txt"; [ "$RR" = 124 ] && { echo "card:neighbors_timeout"; : > "$W/reg1f.txt"; }
              [ -n "$(comm -13 "$W/reg0f.txt" "$W/reg1f.txt")" ] && { echo "card:breaks_neighbors_after_fix"; rc=9; }
            fi
          fi
          # файлы вне allowed-files (safe-outputs отклоняет весь PR: аудит 06.12 - 3 из 9 готовых правок потеряны) - вернуть до коммита;
          # маски те же, что в safe-outputs.create-pull-request.allowed-files выше
          if [ $rc -eq 0 ]; then
            OUT=(); while IFS= read -r f; do [ -n "$f" ] || continue; case "$f" in echo_sync/*|scripts/*|tools/*|nodes/*|artifacts/*|cloud_context/*|tests/test_card_*.py) ;; */*) OUT+=("$f");; *.py|*.md|*.json) ;; *) OUT+=("$f");; esac; done < <(git status --porcelain -uall | cut -c4- | sed -E 's/.* -> //')
            if [ ${#OUT[@]} -gt 0 ]; then
              echo "card:outside_allowed ${OUT[*]}"
              for f in "${OUT[@]}"; do git checkout -q -- "$f" 2>/dev/null || rm -f -- "$f"; done
              python -m pytest -x -q -p no:cacheprovider "${TF[@]}" > "$W/after.txt" 2>&1; rc=$?; tail -n 5 "$W/after.txt"
              [ $rc -eq 0 ] || echo "card:needs_files_outside_allowed"
            fi
          fi
          if [ $rc -eq 0 ] && [ -n "$(git status --porcelain)" ]; then
            find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null; find . -name "*.pyc" -delete 2>/dev/null
            # в коммит - только маски allowed-files: прогоны тестов создают .pyc и файлы вроде «None» уже после отката выше
            # (06.12 00:00-00:25 UTC 16 из 16 готовых правок отклонены safe-outputs из-за них); после коммита дерево = коммит
            git checkout -q -b "ghaw/$ID" && git add -A
            DROP=(); while IFS= read -r f; do [ -n "$f" ] || continue; case "$f" in echo_sync/*|scripts/*|tools/*|nodes/*|artifacts/*|cloud_context/*|tests/test_card_*.py) ;; */*) DROP+=("$f");; *.py|*.md|*.json) ;; *) DROP+=("$f");; esac; done < <(git diff --cached --name-only)
            [ ${#DROP[@]} -gt 0 ] && { echo "card:dropped_from_commit ${DROP[*]}"; git reset -q -- "${DROP[@]}"; }
            if git diff --cached --quiet; then STATUS=failed; echo "sig=card:only_files_outside_allowed"
            else git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "$ID: aider" && STATUS=ready || STATUS=failed; fi
            git checkout -q -- . 2>/dev/null; git clean -fdq 2>/dev/null
          else STATUS=failed; echo "sig=card:tests_red_or_no_diff rc=$rc"; fi
        fi
      fi
      echo "status=$STATUS" >> "$GITHUB_OUTPUT"; echo "ghaw-status card=$ID status=$STATUS" | tee -a "$GITHUB_STEP_SUMMARY"
      # какая модель отвечала (журнал готового LiteLLM-прокси) - выбор лестницы моделей только по замеру, не угадыванием
      grep -oE 'acompletion\(model=[^)]+\)[^"]{0,16}|RateLimitError|ServiceUnavailableError|Timeout|quotaId[^A-Za-z]{0,8}[A-Za-z_-]+|retryDelay[^0-9]{0,8}[0-9]+' "$T/litellm.log" 2>/dev/null | sort | uniq -c | sort -rn | head -14 | sed 's/^/litellm-stat /' || true
      python3 - "$STATUS" "$W/meta.json" "${TF[@]}" <<'PY'
      import json,sys
      p="/tmp/gh-aw/agent/card.json"; c=json.load(open(p)); st=sys.argv[1]
      if st=="failed": c["failed"]=True
      if st=="already_done": c["already_done"]=True
      json.dump(c,open(p,"w"))
      m=json.load(open(sys.argv[2]))
      json.dump({"affected_tests":[t for t in sys.argv[3:] if t.startswith("tests/")],"code_files":m.get("code_files",[]),"test_files_added":m.get("test_files_added",[]),"mode":m.get("mode")},open("/tmp/gh-aw/agent/aider_meta.json","w"))
      PY
      pkill -f "litellm --config" || true
  - name: Stage 2 - harness without a model (writes the PR and finishes the claim)
    run: |
      python3 -I - <<'PY'
      import json, shlex, base64, subprocess, os
      c = json.load(open("/tmp/gh-aw/agent/card.json"))
      fin = lambda outcome: "work-queue work_queue_claim_finish " + shlex.quote(json.dumps({"claim_handle": c["claim_handle"], "outcome": outcome}))
      lines = ["#!/bin/bash", "set -u"]
      if c.get("failed"):
          lines.append(fin("failed"))
      elif c.get("already_done"):
          lines.append(fin("completed"))   # already_done: тест карточки зелёный на базе, PR не нужен
      else:
          files = subprocess.run(["git", "diff", "--name-only", "HEAD~1", "HEAD"], capture_output=True, text=True).stdout.split()
          meta = {}
          try: meta = json.load(open("/tmp/gh-aw/agent/aider_meta.json"))
          except Exception: pass
          meta.update({"id": c["card_id"], "order": c.get("order", 0)})
          meta.setdefault("affected_tests", [f for f in files if f.startswith("tests/") and f.endswith(".py")])
          body = c["title"] + "\n\nMETA " + base64.b64encode(json.dumps(meta, ensure_ascii=False).encode()).decode()
          pr = {"title": c["card_id"] + ": " + c["title"], "body": body, "branch": "ghaw/" + c["card_id"]}
          lines.append("safeoutputs create_pull_request " + shlex.quote(json.dumps(pr, ensure_ascii=False)))
          lines.append(fin("completed"))
      lines.append("""echo '{"type":"result","status":"success","stats":{}}'""")
      open("/tmp/gh-aw/agent/harness.sh", "w").write(chr(10).join(lines) + chr(10))
      os.chmod("/tmp/gh-aw/agent/harness.sh", 0o755)
      PY
jobs:
  kick-dispatcher:
    needs: [safe_outputs]
    if: always()
    runs-on: ubuntu-latest
    timeout-minutes: 3
    permissions:
      actions: write
    steps:
      - name: Kick dispatcher (workflow_dispatch by GITHUB_TOKEN)
        env:
          GH_TOKEN: ${{ github.token }}
          GH_REPO: ${{ github.repository }}
        run: gh workflow run ghaw-toy-dispatcher.lock.yml --ref main
concurrency:
  group: "gh-aw-ghaw-echo-worker-${{ github.run_id }}"
  cancel-in-progress: false
timeout-minutes: 30
strict: true
---

# Worker

The harness script performs all actions; no model decision is required.
