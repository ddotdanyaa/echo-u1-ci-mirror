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
      # штатный кэш pip (как в trunk-ci): колёса litellm/aider/mini-swe-agent/требований продукта не качаются заново на каждом
      # исполнителе (замер 07.12, прогон 47839125774: установка 76 с из 90 с подготовки ступени 1). Кэш общий для всех venv задания.
      cache: pip
      cache-dependency-path: .echo/requirements.txt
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
      git show FETCH_HEAD:.github/ghaw/card_attempt.sh > "$W/card_attempt.sh"; source "$W/card_attempt.sh"   # card_main/card_attempt: шаг кода и ворота, k=3 попытки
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
      # шаг кода и ворота (k=3 независимые попытки той же карточки в git worktree, победитель - первый слот с зелёными воротами): .github/ghaw/card_attempt.sh на main
      card_main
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
  - name: Улика попыток (артефакт ev-<card_id>, по слотам)
    if: always() && steps.aider.outputs.ev_name != ''
    uses: actions/upload-artifact@v4
    with:
      name: ${{ steps.aider.outputs.ev_name }}
      path: /tmp/ev/
      retention-days: 7
      if-no-files-found: ignore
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
