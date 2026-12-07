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
    max-patch-files: 100   # ROW-H31-10.v2 удаляет 79 файлов (41 модуль echo_sync + 37 тестов карточек + tools); было 20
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
      - tests/test_*.py
      - tests/registry/**
      - tests/verify/**
      - '*.py'
      - '*.md'
      - '*.json'
      # gh-aw globPatternToRegex: * = [^/]*, matchBase нет - '*.py' ловит только корень; мусорные пути ROW-fac-165.v2 (удаление патчем ступени 0) - точные маски
      - 'ANALYSIS_20261105/**'
      - 'Final file:tests/**'
      - 'file:tests/**'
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
      fs.writeFileSync("/tmp/old_tests.lst", (card.old_tests || []).map(o => o && o.path).filter(Boolean).join("\n") + "\n");   // old_tests карточки: ступень 0b разрешает правку и удаление этих старых тестов патчем
      fs.writeFileSync("/tmp/gh-aw/agent/card.json", JSON.stringify({ claim_handle: a.claims[0].handle, card_id: w.card_id, title: w.title, order: w.order || 0 }));
      let patch = "";
      if (w.patch_b64) patch = Buffer.from(w.patch_b64, "base64").toString("utf8");
      else if (w.patch_path) { try { sh("git fetch -q origin factory-gates"); patch = cp.execSync(`git show FETCH_HEAD:${w.patch_path}`, { maxBuffer: 64 << 20 }).toString("utf8"); } catch (e) { patch = ""; } }
      let ok = false, s0 = "";
      if (patch) {
        fs.writeFileSync("/tmp/card.patch", patch);
        try { sh(`git checkout -q -b ghaw/${w.card_id}`); sh("git apply --index --3way /tmp/card.patch");
          sh(`git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "${w.card_id}: ${w.title.replace(/"/g, "")}"`); ok = true; } catch (e) { sh("git reset -q --hard HEAD"); sh("git checkout -q -"); try { sh(`git branch -D ghaw/${w.card_id}`); } catch (e2) {}
          // конфликт со свежими вливаниями: раньше ступень молча сдавалась и карточка шла в LLM-шаг как «подсказка». Теперь готовый патч - в Aider на перенос
          s0 = "patch_merge"; console.log("stage0=patch_merge: git apply --3way не принял готовый патч, он уйдёт в Aider на перенос на текущую базу"); }
      }
      const base = cp.execSync("git rev-parse HEAD").toString().trim();
      const o = process.env.GITHUB_OUTPUT;
      fs.appendFileSync(o, `need_aider=${ok ? "" : "1"}\ns0_mode=${s0}\nbase_sha=${base}\ncard=${JSON.stringify(card)}\n`);
      fs.appendFileSync(o, `hint<<GHAW_EOF\n${patch}\nGHAW_EOF\n`);
      JS
  - name: Python 3.12 для aider-chat (на образе раннера python3 новее 3.12, aider 0.86.2 его не ставится)
    uses: actions/setup-python@v5
    with:
      python-version: '3.12'
  # Штатный кэш pip со своим ключом: колёса litellm/aider/mini-swe-agent и требований продукта не качаются заново на каждом исполнителе
  # (замер 07.12, прогон 47839125774: установка 76 с из 90 с подготовки ступени 1). Кэш setup-python (cache: pip) брал ключ только по
  # .echo/requirements.txt, совпадал с кэшем trunk-ci (точное попадание не пересохраняется) - пакетов исполнителя в нём не было (прогон 47849261890).
  # Версии в ключе - те же, что в pip install ступени 1: смена версии там = смена ключа здесь.
  - name: кэш pip исполнителя
    uses: actions/cache@v4
    with:
      path: ~/.cache/pip
      key: ghaw-pip-${{ runner.os }}-py312-litellm1.112.2-aider0.86.2-mswea2.4.6-${{ hashFiles('.echo/requirements.txt') }}
      restore-keys: |
        ghaw-pip-${{ runner.os }}-py312-
  - name: Stage 0b - проверка готового патча до PR (тесты карточки, сбор тестов не хуже базы)
    id: port
    if: steps.stage0.outputs.need_aider != '1'
    run: |
      set +e
      # путь R (06.12 12:10 UTC): патч ступени 0 открывал PR без единой проверки - тесты PORT не собирались на claude/one
      # (ERROR collecting tests/test_card_port_u106/u120/e90/r31_1), пачки Trunk из 8 падали и делились. Те же проверки, что
      # у пути Aider: тесты патча зелёные, ошибок сбора тестов не больше, чем на базе (HEAD~1). Красное - карточка failed, PR нет.
      fail() { echo "::warning::$1"; echo "ghaw-status port $1" | tee -a "$GITHUB_STEP_SUMMARY"; python3 -I -c 'import json;p="/tmp/gh-aw/agent/card.json";c=json.load(open(p));c["failed"]=True;json.dump(c,open(p,"w"))'; exit 0; }
      # каскад (владелец 06.12: «отдавать конфликтный патч в Aider в режиме патч merge»): патч лёг, но его тесты красные или сбор хуже базы -
      # не провал карточки, а ступень Aider с этим патчем-подсказкой (s0_mode=patch_merge). 07.12: 15 из 57 запусков кончались port:card_tests_red без Aider.
      to_aider() { echo "::notice::$1 -> Aider patch_merge"; echo "ghaw-status port $1 -> aider" | tee -a "$GITHUB_STEP_SUMMARY"; git worktree remove --force /tmp/base0 2>/dev/null; B=$(git rev-parse --abbrev-ref HEAD); git reset -q --hard HEAD; git checkout -q - && git branch -q -D "$B"; echo "to_aider=1" >> "$GITHUB_OUTPUT"; exit 0; }
      pip install -q --disable-pip-version-check "pytest==9.1.1" "pytest-xdist==3.8.0" -r .echo/requirements.txt > /tmp/pip0b.txt 2>&1 || { tail -n 5 /tmp/pip0b.txt; fail "port:pip_failed"; }
      export PYTHONDONTWRITEBYTECODE=1
      mapfile -t TF < <(git diff --name-only --diff-filter=AM HEAD~1 HEAD -- tests | grep -E '(^|/)test_[^/]*\.py$')
      # патч только помощника тестов (кит tests/verify/<семья>/*_kit.py, файлов test_*.py нет): импорт помощника + сбор тестов ниже
      mapfile -t HF < <(git diff --name-only --diff-filter=AM HEAD~1 HEAD -- tests | grep -E '\.py$' | grep -vE '(^|/)(test_[^/]*|conftest)\.py$')
      echo "тесты патча: ${TF[*]:-нет}; помощники тестов: ${HF[*]:-нет}"
      git diff --name-only --diff-filter=MDR HEAD~1 HEAD -- tests | grep -E '(^|/)test_[^/]*\.py$' | grep -v '^tests/verify/' | grep -vxFf /tmp/old_tests.lst | grep -q . && fail "port:old_test_changed"   # готовый патч не правит существующие тесты (old_tests - только у карточек шага кода)
      if [ ${#TF[@]} -gt 0 ]; then
        timeout 900 python -m pytest -q -p no:cacheprovider -n auto "${TF[@]}" > /tmp/port_t.txt 2>&1; rc=$?; tail -n 15 /tmp/port_t.txt
        [ $rc -eq 0 ] || to_aider "port:card_tests_red rc=$rc"
      elif [ ${#HF[@]} -gt 0 ]; then
        for f in "${HF[@]}"; do
          m=${f%.py}; m=${m//\//.}
          python -c 'import importlib,sys; sys.path.insert(0,"."); importlib.import_module(sys.argv[1])' "$m" > /tmp/imp0b.txt 2>&1 || { tail -n 8 /tmp/imp0b.txt; fail "port:helper_import $f"; }
          echo "импорт помощника $m: ok"
        done
      elif [ -n "$(git diff --name-only --diff-filter=D HEAD~1 HEAD)" ]; then
        echo "патч удаляет файлы, тестов в нём нет: проверка - сбор тестов не хуже базы (ниже)"   # ROW-H31-10.v2, ROW-fac-165.v2
      else
        fail "port:no_tests"
      fi
      python -m pytest --collect-only -q -p no:cacheprovider tests > /tmp/col1.txt 2>&1; E1=$(grep -cE '^ERROR ' /tmp/col1.txt)
      E0=0
      if [ "$E1" -gt 0 ]; then
        git worktree add -q /tmp/base0 HEAD~1 && (cd /tmp/base0 && python -m pytest --collect-only -q -p no:cacheprovider tests > /tmp/col0.txt 2>&1)
        E0=$(grep -cE '^ERROR ' /tmp/col0.txt 2>/dev/null); E0=${E0:-0}
      fi
      echo "ошибок сбора тестов: база $E0, с патчем $E1"
      [ "$E1" -gt "$E0" ] && { grep -E '^ERROR ' /tmp/col1.txt | head -10; to_aider "port:breaks_collection $E0 -> $E1"; }
      echo "ghaw-status port ok" | tee -a "$GITHUB_STEP_SUMMARY"
  - name: Stage 1 - готовые LiteLLM proxy + Aider (только когда ступень 0 не применила патч)
    id: aider
    if: steps.stage0.outputs.need_aider == '1' || steps.port.outputs.to_aider == '1'
    env:
      GIGACHAT_API_KEY: ${{ secrets.GIGACHAT_API_KEY }}
      GIGACHAT_API_KEY_KIRA: ${{ secrets.GIGACHAT_API_KEY_KIRA }}
      GIGACHAT_API_KEY_3: ${{ secrets.GIGACHAT_API_KEY_3 }}
      GIGACHAT_API_KEY_4: ${{ secrets.GIGACHAT_API_KEY_4 }}
      GIGACHAT_API_KEY_5: ${{ secrets.GIGACHAT_API_KEY_5 }}
      GIGACHAT_API_KEY_6: ${{ secrets.GIGACHAT_API_KEY_6 }}
      GIGACHAT_API_KEY_7: ${{ secrets.GIGACHAT_API_KEY_7 }}
      GIGACHAT_API_KEY_8: ${{ secrets.GIGACHAT_API_KEY_8 }}
      GIGACHAT_API_KEY_9: ${{ secrets.GIGACHAT_API_KEY_9 }}
      GIGACHAT_API_KEY_10: ${{ secrets.GIGACHAT_API_KEY_10 }}
      GIGACHAT_API_KEY_11: ${{ secrets.GIGACHAT_API_KEY_11 }}
      GIGACHAT_API_KEY_12: ${{ secrets.GIGACHAT_API_KEY_12 }}
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GEMINI_API_KEY_2: ${{ secrets.GEMINI_API_KEY_2 }}
      OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
      COHERE_API_KEY: ${{ secrets.COHERE_API_KEY }}
      CARD_JSON: ${{ steps.stage0.outputs.card }}
      S0_MODE: ${{ steps.port.outputs.to_aider == '1' && 'patch_merge' || steps.stage0.outputs.s0_mode }}
      HINT_PATCH: ${{ steps.stage0.outputs.hint }}
    run: |
      set +e; set -uo pipefail   # шелл раннера запускает bash -e: красный pytest не должен убивать шаг
      T="${RUNNER_TEMP:-/tmp}"; W=/tmp/ghaw-w; mkdir -p "$W" /tmp/aider
      fail() { case "$1" in infra:*) echo "::warning::$1"; echo "sig=$1"; exit 1;; esac; echo "::warning::$1"; echo "status=failed" >> "$GITHUB_OUTPUT"; python3 -I -c 'import json;p="/tmp/gh-aw/agent/card.json";c=json.load(open(p));c["failed"]=True;json.dump(c,open(p,"w"))'; exit 0; }
      git fetch -q origin main
      echo '__pycache__/' >> .git/info/exclude; echo '*.pyc' >> .git/info/exclude   # байткод прогонов не виден git: готовый exclude вместо своего отсева
      git show FETCH_HEAD:.github/litellm/config.yaml > "$W/litellm.yaml"
      git show FETCH_HEAD:.github/ghaw/card2task.py > "$W/card2task.py"
      git show FETCH_HEAD:.github/ghaw/test_imports.py > "$W/test_imports.py"
      git show FETCH_HEAD:.github/ghaw/mswea_step.sh > "$W/mswea_step.sh"   # запасной исполнитель mini-swe-agent (mswea_code)
      git show FETCH_HEAD:.github/ghaw/aider_step.sh > "$W/aider_step.sh"   # шаг кода: code_step, aider_code (лестница моделей)
      git show FETCH_HEAD:.github/ghaw/fast_tests.sh > "$W/fast_tests.sh"
      git show FETCH_HEAD:.github/ghaw/early_check.sh > "$W/early_check.sh"; source "$W/early_check.sh"; early_no_tests   # ранний отказ без теста и сбой трубы: правила - в этом файле на main
      python3 -m venv "$T/vl"; python3 -m venv "$T/va"; python3 -m venv "$T/vm"
      "$T/vl/bin/pip" install -q --disable-pip-version-check "litellm[proxy]==1.112.2" & p1=$!
      "$T/va/bin/pip" install -q --disable-pip-version-check "aider-chat==0.86.2" "pytest==9.1.1" "ruff==0.12.12" "pytest-xdist==3.8.0" & p2=$!
      "$T/vm/bin/pip" install -q --disable-pip-version-check "mini-swe-agent==2.4.6" & p3=$!
      wait $p1 && wait $p2 || fail "infra:pip_install_failed"
      llm_keys
      wait $p3 || echo "mswea: установка mini-swe-agent не удалась - запасной агент выключен"
      [ -f .echo/requirements.txt ] && "$T/va/bin/pip" install -q --disable-pip-version-check -r .echo/requirements.txt
      export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 16)"; echo "::add-mask::$LITELLM_MASTER_KEY"
      LITELLM_LOG=INFO nohup "$T/vl/bin/litellm" --config "$W/litellm.yaml" --host 127.0.0.1 --port 4000 > "$T/litellm.log" 2>&1 &
      LREADY=0; for i in $(seq 1 60); do curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1 && { echo "litellm готов за $i c"; LREADY=1; break; }; sleep 1; done
      [ "$LREADY" = 1 ] || fail "infra:litellm_not_ready"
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
          # стык 2: тест строки из verify (factory-gates) зелёный на базе - в PR уходит сам охранный тест с китом (строка закрывается коммитом с тестом)
          mapfile -t NEWT < <(git ls-files --others --exclude-standard -- tests/verify)
          if [ ${#NEWT[@]} -gt 0 ]; then
            echo "охранный тест в PR: ${NEWT[*]}"
            git checkout -q -b "ghaw/$ID" && git add -- "${NEWT[@]}" && git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "$ID: охранный тест строки" && STATUS=ready || STATUS=failed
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
          on_base() { if [ -z "$(git status --porcelain)" ]; then "$@"; return; fi
            git stash push -q -u || { echo "card:stash_failed"; return 1; }; "$@"; git stash pop -q || echo "card:stash_pop_failed"; }
          col_run() { python -m pytest --collect-only -q -p no:cacheprovider tests > "$1" 2>&1; }
          # быстрые тесты проекта (< 1 с): база фоном, пока Aider ждёт модель; логика - .github/ghaw/fast_tests.sh на main
          source "$W/fast_tests.sh"; fast_start
          code_step
          # запасной исполнитель: только режим patch и только когда Aider (coder + strong) не довёл тест до зелёного; дальше прежняя цепочка
          if [ $rc -ne 0 ] && [ "$MODE" = patch ]; then source "$W/mswea_step.sh"; mswea_code; fi
          # тест карточки невыполним правкой кода (разбор 06.12 04:33: 5 из 6 провалов) или ответ модели не в формате правки - второй вариант
          # теста с текстом падения и снова шаг кода (план 00.8: k > 1 по названной причине; срок задания 30 мин - по остатку времени шага)
          if [ $rc -ne 0 ] && [ "$MODE" = card ] && [ $SECONDS -lt 900 ]; then
            echo "card:retry_test rc=$rc за $SECONDS c"
            { cat "$W/task_test.txt"; echo; echo "Прошлый вариант этого теста не удалось сделать зелёным правкой кода проекта. Его падение:"; grep -E '^E  |Error|assert' "$W/after.txt" | head -12
              echo "Ответ модели, правившей код:"; tail -n 20 /tmp/aider/chat.history.md | grep -vE '^(<<<<<<<|=======|>>>>>>>)' | cut -c1-300; echo "Напиши тест заново по тем же правилам, без этой ошибки."; } > "$W/task_test2.txt"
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
          [ $RC_CARD -eq 0 ] && [ $rc -ne 0 ] && [ "$MODE" = patch ] && { source "$W/mswea_step.sh"; mswea_after_gates; }   # ворота не пройдены - ступень mini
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
            git checkout -q -b "ghaw/$ID" && git add -A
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
          # ветка PR - та, в которую ступень 0/1 сделала коммит (правда дерева); имя из card_id расходилось с очищенным ID
          # ступени 1 (07.12: ROW-Н1.v1 -> коммит в ghaw/ROW-_1.v1, PR просил ghaw/ROW-Н1.v1 - 4 карточки «ready» без PR)
          branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
          files = subprocess.run(["git", "diff", "--name-only", "HEAD~1", "HEAD"], capture_output=True, text=True).stdout.split()
          meta = {}
          try: meta = json.load(open("/tmp/gh-aw/agent/aider_meta.json"))
          except Exception: pass
          meta.update({"id": c["card_id"], "order": c.get("order", 0)})
          meta.setdefault("affected_tests", [f for f in files if f.startswith("tests/") and f.endswith(".py")])
          body = c["title"] + "\n\nMETA " + base64.b64encode(json.dumps(meta, ensure_ascii=False).encode()).decode()
          pr = {"title": c["card_id"] + ": " + c["title"], "body": body, "branch": branch}
          if branch.startswith("ghaw/") and files:
              lines.append("safeoutputs create_pull_request " + shlex.quote(json.dumps(pr, ensure_ascii=False)))
              lines.append(fin("completed"))
          else:   # «ready» без коммита в ветке ghaw/ - дефект обвязки, не успех: completed без PR терял строку молча
              print("ghaw-status harness:ready_without_branch branch=" + branch)
              lines.append(fin("failed"))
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
  # 06.12 08:25 UTC: задание conclusion шло в общей группе по одному (~1 в минуту), очередь итогов отстала на ~3 ч,
  # места пула gh-aw держались до итога, и диспетчер выдавал 5 исполнителей из 20. Готовая настройка gh-aw:
  # своя группа conclusion на каждый запуск (docs reference/concurrency.md, job-discriminator).
  job-discriminator: ${{ github.run_id }}
timeout-minutes: 80
strict: true
---

# Worker

The harness script performs all actions; no model decision is required.
