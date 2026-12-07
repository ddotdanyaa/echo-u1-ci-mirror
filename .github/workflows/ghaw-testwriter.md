---
name: GHAW Testwriter
description: Писатель охранных тестов строк бэклога - копия ghaw-research (mini-swe-agent через LiteLLM, harness без модели, PR в factory-gates); задание - тест verify/tests/verify/<кат>/test_v_<ID>.py, проверка - красный на claude/one по assert
on:
  workflow_dispatch:
    inputs:
      row:
        description: 'ID строки бэклога из NEEDTEST, например U94.6 (буквы, цифры, точка, дефис)'
        required: true
        type: string
permissions:
  contents: read
  actions: read
  pull-requests: read
environment: agents
engine:
  id: gemini
  model: gemini-3.1-flash-lite
  command: /tmp/gh-aw/agent/harness.sh
timeout-minutes: 90
concurrency:
  group: "gh-aw-ghaw-testwriter-${{ github.run_id }}"
  cancel-in-progress: false
  job-discriminator: ${{ github.run_id }}
checkout:
  ref: factory-gates
  fetch-depth: 1
network:
  allowed: [defaults, generativelanguage.googleapis.com]
safe-outputs:
  threat-detection: false
  require-agent-success: true
  create-pull-request:
    base-branch: factory-gates
    # база factory-gates сдвигается во время прогона (autofeed, выгрузка бэклога): штатное дополучение истории, иначе готовый файл теряется
    allow-full-history-fetch: true
    draft: false
    protected-files: blocked
    fallback-as-issue: false
    max-patch-files: 2
    title-prefix: "verify-test: "
    allowed-files:
      - 'verify/tests/verify/**/test_v_*.py'
      - 'intake/testwriter/*.fail.json'
pre-agent-steps:
  - name: Дерево claude/one с охранными тестами factory-gates (только недостающие файлы, как verify-rows) и строка бэклога
    env:
      ROW_ID: ${{ github.event.inputs.row }}
    run: |
      set -euo pipefail
      python3 -I -c 'import os,re,sys;sys.exit(0 if re.fullmatch(r"[\w.-]{1,40}", os.environ["ROW_ID"]) else 1)' || { echo "плохой ID строки"; exit 1; }
      KEY=$(python3 -I -c 'import os,re;print(re.sub(r"[^\w]+","_",os.environ["ROW_ID"]).strip("_"))')   # кириллица остаётся (С5 -> test_v_С5.py)
      echo "$KEY" > /tmp/tw_key.txt
      awk -v id="## ROW-$ROW_ID " 'index($0,id)==1{f=1} f&&/^## ROW-/&&index($0,id)!=1{exit} f' intake/backlog_echo_open.md > /tmp/row.md
      [ -s /tmp/row.md ] || { echo "строки $ROW_ID нет в intake/backlog_echo_open.md"; exit 1; }
      # отчёт исследования строки «не код» с итогом не_сделано (ghaw-research, слит автоподачей): что именно не выполнено и где в коде
      rm -f /tmp/research.md; [ -f "research/$ROW_ID.md" ] && cp "research/$ROW_ID.md" /tmp/research.md && echo "есть исследование research/$ROW_ID.md"
      git fetch -q --depth=1 origin claude/one
      git archive -o /tmp/one.tar FETCH_HEAD && mkdir -p one && tar -x -f /tmp/one.tar -C one
      echo "claude/one=$(git rev-parse FETCH_HEAD)" | tee /tmp/tw_sha.txt
      (cd verify && find tests -type f -name '*.py' | sort) | while read -r f; do [ -e "one/$f" ] || { mkdir -p "one/$(dirname "$f")"; cp "verify/$f" "one/$f"; }; done
      if [ -e "verify/tests/verify/*/test_v_$KEY.py" ] || ls verify/tests/verify/*/test_v_$KEY.py >/dev/null 2>&1; then echo "тест test_v_$KEY.py уже есть в factory-gates"; exit 1; fi
      printf 'one/\n' >> .git/info/exclude
      git checkout -q -b "verify-$KEY"
      git config user.name 'ghaw-testwriter'; git config user.email 'ghaw-testwriter@users.noreply.github.com'
  - name: Python 3.12
    uses: actions/setup-python@v5
    with:
      python-version: '3.12'
  - name: Писатель теста - готовые LiteLLM proxy (группа coder) + mini-swe-agent; проверка красного теста без модели; до 2 повторов с текстом ошибки
    id: writer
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
      ROW_ID: ${{ github.event.inputs.row }}
    run: |
      set +e
      T="${RUNNER_TEMP:-/tmp}"; W=/tmp/ghaw-t; mkdir -p "$W" /tmp/gh-aw/agent
      KEY=$(cat /tmp/tw_key.txt); ROOT=$(pwd)
      git fetch -q origin main && git show FETCH_HEAD:.github/litellm/config.yaml > "$W/litellm.yaml"
      python3 -m venv "$T/vl"; python3 -m venv "$T/vm"; python3 -m venv "$T/vp"
      "$T/vl/bin/pip" install -q --disable-pip-version-check "litellm[proxy]==1.112.2" & p1=$!
      "$T/vm/bin/pip" install -q --disable-pip-version-check "mini-swe-agent==2.4.6" & p3=$!
      # pytest и pytest-timeout - только из требований продукта (одна правда; свой закреп 2.3.1 против 2.4.0 продукта ронял установку)
      "$T/vp/bin/pip" install -q --disable-pip-version-check -r one/.echo/requirements.txt > "$W/pipp.txt" 2>&1 & p4=$!
      wait $p1 && wait $p3 && wait $p4 || { tail -n 5 "$W/pipp.txt"; echo "сбой трубы: установка пакетов не прошла - строка $ROW_ID не сожжена"; exit 1; }
      git show FETCH_HEAD:.github/litellm/keys_filter.py > "$W/keys_filter.py"; "$T/vl/bin/python" -I "$W/keys_filter.py" "$W/litellm.yaml" || { echo "сбой трубы: конфиг ключей LiteLLM"; exit 1; }
      export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 16)"; echo "::add-mask::$LITELLM_MASTER_KEY"
      LITELLM_LOG=INFO nohup "$T/vl/bin/litellm" --config "$W/litellm.yaml" --host 127.0.0.1 --port 4000 > "$T/litellm.log" 2>&1 &
      for i in $(seq 1 60); do curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1 && { echo "litellm готов за $i c"; break; }; sleep 1; done
      export OPENAI_API_KEY="$LITELLM_MASTER_KEY" OPENAI_API_BASE=http://127.0.0.1:4000/v1
      export PATH="$T/vp/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
      DIRS=$(ls one/tests/verify | grep -v __pycache__ | tr '\n' ' ')
      # детерминированная проверка (без модели): один файл теста на ЧИСТОМ дереве claude/one (+ охранные тесты factory-gates),
      # красный по assert, без skip/xfail. Прочие файлы, которые модель создала или поменяла, в PR не идут и на итог не влияют
      cat > "$W/check.py" <<'PY'
      import glob, json, os, re, shutil, subprocess, sys
      import xml.etree.ElementTree as ET
      key = sys.argv[1]
      want = [p[4:] for p in glob.glob("one/tests/verify/*/test_v_%s.py" % key)]
      def out(ok, why, extra=""):
          if not ok: extra = "(проверка на чистом дереве claude/one, в нём только твой файл теста)\n" + extra
          print(json.dumps({"ok": ok, "reason": why, "detail": extra[-1800:], "file": want[0] if want else ""}, ensure_ascii=False)); sys.exit(0)
      if len(want) != 1: out(False, "no_file", "нет ровно одного файла tests/verify/<кат>/test_v_%s.py (найдено %d)" % (key, len(want)))
      src = open("one/" + want[0], encoding="utf-8").read()
      C = "/tmp/tw_clean"; shutil.rmtree(C, ignore_errors=True); os.makedirs(C)
      subprocess.run(["tar", "-x", "-f", "/tmp/one.tar", "-C", C], check=True)
      for d, _, fs in os.walk("verify/tests"):
          for f in fs:
              t = os.path.join(C, os.path.relpath(os.path.join(d, f), "verify"))
              if f.endswith(".py") and not os.path.exists(t): os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy(os.path.join(d, f), t)
      os.makedirs(os.path.dirname(os.path.join(C, want[0])), exist_ok=True); shutil.copy("one/" + want[0], os.path.join(C, want[0]))
      os.chdir(C)
      if re.search(r"pytest\.(mark\.)?(skip|xfail|importorskip)|\bxfail\b", src): out(False, "skip_xfail", "в файле skip/xfail/importorskip")
      if os.path.exists("/tmp/tw_j.xml"): os.remove("/tmp/tw_j.xml")
      r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--timeout=120", "--junitxml=/tmp/tw_j.xml", want[0]], capture_output=True, text=True, timeout=900)
      tail = (r.stdout + r.stderr)[-1800:]
      try: root = ET.parse("/tmp/tw_j.xml").getroot()
      except Exception: out(False, "no_junit", tail)
      cases = list(root.iter("testcase"))
      if not cases: out(False, "no_tests", tail)
      BAD = re.compile(r"ImportError|ModuleNotFoundError|NameError|SyntaxError|IndentationError|TypeError|AttributeError|fixture '[^']+' not found|UnboundLocalError")
      fails = 0
      for c in cases:
          if c.find("skipped") is not None: out(False, "skip_xfail", "тест пропущен: " + c.get("name", ""))
          e = c.find("error")
          if e is not None: out(False, "collect_or_fixture_error", ((e.get("message") or "") + "\n" + (e.text or ""))[-1500:])
          f = c.find("failure")
          if f is not None:
              fails += 1; body = (f.get("message") or "") + "\n" + (f.text or "")
              if BAD.search(body): out(False, "not_assert", body[-1500:])
              if not re.search(r"AssertionError|^E +assert |assert ", body, re.M): out(False, "not_assert", body[-1500:])
      if fails == 0: out(False, "green_on_base", "все тесты зелёные на claude/one: охранный тест должен быть красным до правки продукта")
      out(True, "red_by_assert", "упало по assert: %d из %d" % (fails, len(cases)))
      PY
      {
        echo "Ты пишешь охранный тест (pytest) для строки бэклога. Рабочая папка (корень, cd не нужен) - код продукта ветки claude/one. Интернет не нужен."
        echo "Строка бэклога лежит в файле /tmp/row.md: прочитай её целиком (cat /tmp/row.md). ID строки: $ROW_ID. Нужная проверка - в поле приёмки («Acceptance», «Приёмка», «Готово, когда»)."
        [ -s /tmp/research.md ] && echo "По строке есть отчёт исследования /tmp/research.md (прочитай целиком): тест проверяет то, что в нём названо невыполненным, через указанные там функции и файлы."
        echo "Напиши ровно один новый файл tests/verify/<кат>/test_v_$KEY.py, где <кат> - один из существующих каталогов: $DIRS"
        echo "Выбери каталог по теме строки; посмотри 2-3 соседних файла test_v_*.py в нём и файл *_kit.py рядом (cat, grep -n) - возьми оттуда фикстуры и помощники и тот же стиль импорта."
        echo "Тест гонит НАСТОЯЩИЙ ControlledMedia или хост через те фикстуры и помощники (rig call и подобные), проверяет ПОВЕДЕНИЕ из приёмки строки (что звонок сказал или сделал), а не наличие строки кода и не текст исходника."
        echo "Тест обязан быть КРАСНЫМ на текущем коде и падать на assert поведения (AssertionError), а не на ImportError, NameError, AttributeError, TypeError или отсутствующей фикстуре. Не используй skip, xfail, importorskip."
        echo "Импортируй только то, что есть в дереве (проверь python -c 'import ...'). Других файлов не создавай и не меняй. Запусти свой тест: python -m pytest -x -q <файл> и убедись, что он падает на assert по смыслу приёмки."
        echo "Когда файл готов, отправь итог командой: echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"
      } > "$W/task.txt"
      run_mini() {   # $1 - файл с текстом задания
        (cd one && MSWEA_CONFIGURED=true MSWEA_COST_TRACKING=ignore_errors PAGER=cat timeout 1800 "$T/vm/bin/mini" -c mini_textbased.yaml \
          -c agent.step_limit=120 -c agent.cost_limit=0 -c model.cost_tracking=ignore_errors -y --exit-immediately -o "$W/traj.json" \
          --model-class litellm_textbased -m openai/coder -c model.model_kwargs.custom_llm_provider=openai \
          -c model.model_kwargs.api_base=http://127.0.0.1:4000/v1 -c model.model_kwargs.drop_params=true -c model.model_kwargs.timeout=300 \
          -t "$(cat "$1")" > "$W/mini.log" 2>&1); echo "mini rc=$?"; tail -n 4 "$W/mini.log"
      }
      VERDICT='{"ok":false,"reason":"not_run"}'; ATT=0; INFRA=0
      cp "$W/task.txt" "$W/task_cur.txt"
      while [ $ATT -lt 3 ]; do
        ATT=$((ATT+1)); echo "== попытка $ATT"
        run_mini "$W/task_cur.txt"
        STAT=$(grep -cE 'RateLimitError|ServiceUnavailableError|Timeout|APIConnectionError' "$T/litellm.log" 2>/dev/null)
        VERDICT=$("$T/vp/bin/python" -I "$W/check.py" "$KEY" 2>/dev/null || echo '{"ok":false,"reason":"checker_crash"}')
        echo "проверка: $VERDICT" | cut -c1-600
        python3 -I -c 'import json,sys;sys.exit(0 if json.loads(sys.argv[1])["ok"] else 1)' "$VERDICT" && break
        # сбой трубы (429, тайм-аут) и файла нет - строка не сжигается
        if [ "${STAT:-0}" -gt 0 ] && python3 -I -c 'import json,sys;sys.exit(0 if json.loads(sys.argv[1])["reason"]=="no_file" else 1)' "$VERDICT"; then INFRA=1; echo "сбой трубы: litellm-ошибок $STAT, файла нет"; break; fi
        { cat "$W/task.txt"; echo; echo "Прошлая попытка отклонена проверкой: $(python3 -I -c 'import json,sys;d=json.loads(sys.argv[1]);print(d["reason"])' "$VERDICT")."
          python3 -I -c 'import json,sys;print(json.loads(sys.argv[1]).get("detail",""))' "$VERDICT"
          echo "Исправь файл tests/verify/<кат>/test_v_$KEY.py (или создай его, если его нет) и снова проверь: он должен падать на assert поведения. Других файлов не меняй."; } > "$W/task_cur.txt"
      done
      grep -oE 'RateLimitError|ServiceUnavailableError|Timeout' "$T/litellm.log" 2>/dev/null | sort | uniq -c | sed 's/^/litellm-stat /'
      pkill -f "litellm --config" || true
      OK=0; python3 -I -c 'import json,sys;sys.exit(0 if json.loads(sys.argv[1])["ok"] else 1)' "$VERDICT" && OK=1
      REASON=$(python3 -I -c 'import json,sys;print(json.loads(sys.argv[1])["reason"])' "$VERDICT")
      echo "verdict ok=$OK reason=$REASON attempts=$ATT infra=$INFRA" | tee -a "$GITHUB_STEP_SUMMARY"
      MODE=none
      if [ $OK = 1 ]; then
        F=$(python3 -I -c 'import json,sys;print(json.loads(sys.argv[1])["file"])' "$VERDICT")
        mkdir -p "verify/$(dirname "$F")"; cp "one/$F" "verify/$F"
        git add "verify/$F" && git commit -q -m "verify: test_v_$KEY.py (писатель на claude/one $(cut -c1-19 /tmp/tw_sha.txt | cut -d= -f2), красный по assert)" && MODE=test
      elif [ $INFRA = 0 ]; then
        mkdir -p intake/testwriter
        python3 -I -c 'import json,sys;d=json.loads(sys.argv[1]);json.dump({"row":sys.argv[2],"reason":d["reason"],"attempts":int(sys.argv[3]),"detail":d.get("detail","")[-600:]},open("intake/testwriter/"+sys.argv[4]+".fail.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)' "$VERDICT" "$ROW_ID" "$ATT" "$KEY"
        git add "intake/testwriter/$KEY.fail.json" && git commit -q -m "verify: триаж $ROW_ID ($REASON после $ATT попыток)" && MODE=triage
      fi
      echo "mode=$MODE"
      {
        echo "#!/bin/bash"; echo "set -u"
        if [ $MODE = test ]; then
          printf '%s\n' "safeoutputs create_pull_request '{\"title\":\"$ROW_ID\",\"body\":\"Охранный тест строки $ROW_ID: красный на claude/one по assert, проверено без модели.\",\"branch\":\"verify-$KEY\"}'"
        elif [ $MODE = triage ]; then
          printf '%s\n' "safeoutputs create_pull_request '{\"title\":\"$ROW_ID: триаж $REASON\",\"body\":\"Писатель теста не получил красный тест по assert за $ATT попыток: $REASON.\",\"branch\":\"verify-$KEY\"}'"
        else
          echo "safeoutputs report_incomplete '{\"reason\":\"сбой трубы (429 или тайм-аут), строка $ROW_ID не сожжена\"}'"
        fi
        echo "echo '{\"type\":\"result\",\"status\":\"success\",\"stats\":{}}'"
      } > /tmp/gh-aw/agent/harness.sh
      chmod +x /tmp/gh-aw/agent/harness.sh
---

# GHAW Testwriter

Копия `ghaw-research` с другим заданием: mini-swe-agent через LiteLLM (группа coder) пишет охранный тест `test_v_<ID>.py` для строки бэклога; проверка до PR идёт без модели (красный по assert на вершине claude/one, один файл, без skip/xfail), до двух повторов с текстом ошибки; PR в factory-gates пишет скрипт без модели.
