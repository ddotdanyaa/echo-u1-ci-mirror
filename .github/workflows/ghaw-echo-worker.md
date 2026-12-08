---
name: GHAW Echo Worker
description: Worker очереди gh-aw для claude/one - пачка до K разных карточек за прогон - ступень 0 (patch без модели), 0b проверка порта, ступень 1 готовые LiteLLM proxy + Aider, по PR на карточку пишет скрипт без модели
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
    max: 3   # fac-183: до K PR за прогон (пачка из K разных карточек); K - .github/ghaw/batch_k
    labels: [trunk-merge-queue-submit]
    github-token: ${{ secrets.GH_AW_GITHUB_TOKEN }}
pre-agent-steps:
  - name: Stage 0 - bundle of cards from the claim (до K разных карточек; прежняя нагрузка из одной карточки = пачка из одной)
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
      const claim = a.claims[0], w = claim.work;
      const items = Array.isArray(w.bundle) && w.bundle.length ? w.bundle : [w];   // fac-183: заявка одна, карточек в ней до K; старая нагрузка - пачка из одной
      const B = "/tmp/gh-aw/agent/bundle";
      fs.mkdirSync(B, { recursive: true });
      const sh = c => cp.execSync(c, { stdio: "inherit" });
      if (items.some(it => !it.patch_b64 && it.patch_path)) { try { sh("git fetch -q origin +refs/heads/factory-gates:refs/ghaw/fg"); } catch (e) {} }
      const put = (f, v) => fs.writeFileSync(f, v);
      items.forEach((it, k) => {
        const d = `${B}/${k + 1}`; fs.mkdirSync(d, { recursive: true });
        const card0 = it.card || { card_id: it.card_id, title: it.title, description: it.description || it.title, testStrategy: it.test_strategy || "" };
        const card = Object.assign({}, card0, { card_id: it.card_id, title: it.title, target: "claude/one" });
        put(`${d}/card.json`, JSON.stringify(card));
        put(`${d}/raw_id`, String(it.card_id)); put(`${d}/title`, String(it.title).replace(/\n/g, " ")); put(`${d}/order`, String(it.order || 0));
        put(`${d}/id`, String(it.card_id).replace(/[^A-Za-z0-9._-]/gu, "_").slice(0, 80));   // как в card2task.py: имя ветки и артефакта
        put(`${d}/old_tests.lst`, (card.old_tests || []).map(o => o && o.path).filter(Boolean).join("\n") + "\n");   // old_tests карточки: ступень 0b разрешает правку и удаление этих старых тестов патчем
        let patch = "";
        if (it.patch_b64) patch = Buffer.from(it.patch_b64, "base64").toString("utf8");
        else if (it.patch_path) { try { patch = cp.execSync(`git show refs/ghaw/fg:${it.patch_path}`, { maxBuffer: 64 << 20 }).toString("utf8"); } catch (e) { patch = ""; } }
        put(`${d}/hint.patch`, patch);
      });
      put(`${B}/n`, String(items.length)); put(`${B}/attempts`, String(items.length === 1 ? (Number(w.attempts) || 1) : 1));   // best-of-3 - эскалация: только пачка из одной карточки с attempts=3
      put("/tmp/gh-aw/agent/claim.json", JSON.stringify({ claim_handle: claim.handle, n: items.length }));
      console.log(`bundle: ${items.length} карточек, claim ${claim.handle}`);
      JS
  - name: Python 3.12 для aider-chat (на образе раннера python3 новее 3.12, aider 0.86.2 его не ставится)
    uses: actions/setup-python@v5
    with:
      python-version: '3.12'
      # штатный кэш pip (как в trunk-ci): колёса litellm/aider/mini-swe-agent/требований продукта не качаются заново на каждом
      # исполнителе (замер 07.12, прогон 47839125774: установка 76 с из 90 с подготовки ступени 1). Кэш общий для всех venv задания.
      cache: pip
      cache-dependency-path: .echo/requirements.txt
  - name: Stage 0/0b/1 - карточки пачки параллельно (ступень 0 патч без модели, 0b проверка порта, ступень 1 готовые LiteLLM proxy + Aider + mini)
    id: aider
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
    run: |
      set +e; set -uo pipefail   # шелл раннера запускает bash -e: красный pytest не должен убивать шаг
      T="${RUNNER_TEMP:-/tmp}"; W=/tmp/ghaw-w; mkdir -p "$W" /tmp/aider
      fail() { case "$1" in infra:*) echo "::warning::$1"; echo "sig=$1"; exit 1;; esac; echo "::warning::$1"; exit 0; }
      git fetch -q origin main
      echo '__pycache__/' >> .git/info/exclude; echo '*.pyc' >> .git/info/exclude   # байткод прогонов не виден git: готовый exclude вместо своего отсева
      git show FETCH_HEAD:.github/litellm/config.yaml > "$W/litellm.yaml"
      git show FETCH_HEAD:.github/ghaw/card2task.py > "$W/card2task.py"
      git show FETCH_HEAD:.github/ghaw/test_imports.py > "$W/test_imports.py"
      git show FETCH_HEAD:.github/ghaw/mswea_step.sh > "$W/mswea_step.sh"   # запасной исполнитель mini-swe-agent (mswea_code)
      git show FETCH_HEAD:.github/ghaw/aider_step.sh > "$W/aider_step.sh"   # шаг кода: code_step, aider_code (лестница моделей)
      git show FETCH_HEAD:.github/ghaw/fast_tests.sh > "$W/fast_tests.sh"
      git show FETCH_HEAD:.github/ghaw/card_attempt.sh > "$W/card_attempt.sh"; source "$W/card_attempt.sh"   # card_main/card_attempt: шаг кода и ворота, k=3 попытки
      git show FETCH_HEAD:.github/ghaw/early_check.sh > "$W/early_check.sh"; source "$W/early_check.sh"   # ранний отказ без теста (early_no_tests, зовёт batch_precheck) и сбой трубы: правила - в этом файле на main
      batch_precheck   # до установки: карточки без патча и без теста отказываются сразу; в LIVE - остальные
      if [ "${#LIVE[@]}" -gt 0 ]; then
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
        export PATH="$T/va/bin:$PATH" OPENAI_API_KEY="$LITELLM_MASTER_KEY" OPENAI_API_BASE=http://127.0.0.1:4000/v1
        export PYTHONDONTWRITEBYTECODE=1
        # карточки пачки идут параллельно, по worktree и ядру на карточку; шаг кода и ворота - .github/ghaw/card_attempt.sh на main
        batch_run
        # какая модель отвечала (журнал готового LiteLLM-прокси) - выбор лестницы моделей только по замеру, не угадыванием
        grep -oE 'acompletion\(model=[^)]+\)[^"]{0,9}(200 OK|Exception( litellm\.[A-Za-z]+)?)|RateLimitError|ServiceUnavailableError|Timeout|quotaId[^A-Za-z]{0,8}[A-Za-z_-]+|retryDelay[^0-9]{0,8}[0-9]+' "$T/litellm.log" 2>/dev/null | sort | uniq -c | sort -rn | head -14 | sed 's/^/litellm-stat /' || true
        python3 -I -c 'import re,sys,collections as C;c=C.Counter((t.group(1),"OK" if s.group(0)[0]=="2" else "Exception") for l in open(sys.argv[1],errors="replace") if "GigaChat" in l for s,t in [(re.search(r"200 OK|Exception",l),re.search(r"timestamp\W+[0-9-]+[T ](\d\d:\d\d)",l))] if s and t);[print("litellm-min",n,t,k) for (t,k),n in sorted(c.items())]' "$T/litellm.log" 2>/dev/null || true   # json_logs: время в поле timestamp (fac-185)
        pkill -f "litellm --config" || true
      fi
      batch_results || exit 1   # итог пачки -> results.json; сбой трубы без готовых карточек - шаг красный, попытка не списывается
  - name: Улика попыток (артефакт ev-<первая card_id>[-bN], файлы по карточкам)
    if: always() && steps.aider.outputs.ev_name != ''
    uses: actions/upload-artifact@v4
    with:
      name: ${{ steps.aider.outputs.ev_name }}
      path: /tmp/ev/
      retention-days: 7
      if-no-files-found: ignore
  - name: Stage 2 - harness without a model (writes the PRs, one per ready card, and finishes the claim)
    run: |
      python3 -I - <<'PY'
      import json, shlex, base64, os
      c = json.load(open("/tmp/gh-aw/agent/claim.json"))
      try: res = json.load(open("/tmp/gh-aw/agent/results.json"))
      except Exception: res = []   # шаг ступени 1 не дошёл до итога без сбоя трубы: все карточки - предметный отказ
      fin = lambda outcome: "work-queue work_queue_claim_finish " + shlex.quote(json.dumps({"claim_handle": c["claim_handle"], "outcome": outcome}))
      lines = ["#!/bin/bash", "set -u"]
      prs = done = 0
      for r in res:
          if r["status"] == "already_done":
              done += 1   # тест карточки зелёный на базе, PR не нужен
          elif r["status"] == "ready":
              # ветка PR - та, в которую ступень 0/1 сделала коммит (правда дерева); имя из card_id расходилось с очищенным ID
              # ступени 1 (07.12: ROW-Н1.v1 -> коммит в ghaw/ROW-_1.v1, PR просил ghaw/ROW-Н1.v1 - 4 карточки «ready» без PR)
              if not (r.get("branch", "").startswith("ghaw/") and r.get("files")):   # «ready» без коммита в ветке ghaw/ - дефект обвязки, не успех
                  print("ghaw-status harness:ready_without_branch card=" + r["id"]); continue
              meta = dict(r.get("meta") or {})
              meta.update({"id": r["card_id"], "order": r.get("order", 0)})
              meta.setdefault("affected_tests", [f for f in r["files"] if f.startswith("tests/") and f.endswith(".py")])
              body = r["title"] + "\n\nMETA " + base64.b64encode(json.dumps(meta, ensure_ascii=False).encode()).decode()   # тот же формат, что читают verify-rows и auto_close
              pr = {"title": r["card_id"] + ": " + r["title"], "body": body, "branch": r["branch"]}
              lines.append("git checkout -q " + shlex.quote(r["branch"]))   # worktrees карточек уже сняты, ветки целы
              lines.append("safeoutputs create_pull_request " + shlex.quote(json.dumps(pr, ensure_ascii=False)))
              prs += 1
      # заявка завершена, если есть хотя бы один PR или already_done; иначе предметный отказ всей пачки (сбой трубы без результата шаг ступени 1 уже оборвал)
      lines.append(fin("completed" if prs or done else "failed"))
      lines.append("""echo '{"type":"result","status":"success","stats":{}}'""")
      open("/tmp/gh-aw/agent/harness.sh", "w").write(chr(10).join(lines) + chr(10))
      os.chmod("/tmp/gh-aw/agent/harness.sh", 0o755)
      PY
jobs:
  # fac-183: сбой трубы одной карточки пачки не списывает её попытку. Заявка кончается completed (PR готовых карточек созданы), а если в пачке
  # была карточка со сбоем трубы (infra:*), это задание краснеет: подача (ghaw-submit-cards) видит Completion красного прогона без PR у карточки
  # и подаёт её заново как сбой трубы (tries_infra), а не как предметный отказ. Новых хранилищ нет: журнал очереди и список красных прогонов читаются и сейчас.
  pipe-flag:
    needs: [agent, safe_outputs]
    if: always() && needs.agent.result == 'success'
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      actions: read
    steps:
      - uses: actions/download-artifact@v4
        continue-on-error: true
        with:
          pattern: ev-*
          path: /tmp/evd
          merge-multiple: true
      - name: Красный прогон, если в пачке была карточка со сбоем трубы
        run: |
          python3 -I - <<'PY'
          import json, sys
          try: r = json.load(open("/tmp/evd/results.json"))
          except Exception: sys.exit(0)
          infra = [x["id"] for x in r if str(x.get("status", "")).startswith("infra:")]
          ok = [x for x in r if x.get("status") in ("ready", "already_done")]
          if infra and ok: print("::error::pipe-flag: сбой трубы у карточек " + " ".join(infra)); sys.exit(1)
          PY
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
      # fac-191: машина освободилась - автоподача пополняет склад сразу. workflow_run в autofeed не срабатывал: прогон исполнителя
      # запускает github-actions[bot] (GITHUB_TOKEN), а GitHub не создаёт событий от таких прогонов (защита от рекурсии; замер 08.12 14:30 UTC);
      # workflow_dispatch - штатное исключение. Лишние запуски схлопывает concurrency autofeed (один идёт, один ждёт).
      - name: Kick autofeed (workflow_dispatch by GITHUB_TOKEN)
        env:
          GH_TOKEN: ${{ github.token }}
          GH_REPO: ${{ github.repository }}
        run: gh workflow run autofeed.yml --ref main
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
