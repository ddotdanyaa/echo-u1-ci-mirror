---
name: GHAW Research
description: Исследовательские и замерные строки бэклога - готовый research-workflow githubnext/agentics (weekly-research), перенастроенный под карточку; отчёт research/<ID>.md PR в factory-gates, детерминированный проверяющий отчёта в post-steps
on:
  workflow_dispatch:
    inputs:
      card_id:
        description: 'ID карточки исследования, например E55.1 (буквы, цифры, точка, дефис)'
        required: true
        type: string
      question:
        description: 'Вопрос исследования'
        required: true
        type: string
      paths:
        description: 'Пути для чтения (через пробел, относительно корня ветки claude/one; лежат в каталоге src/)'
        required: false
        default: ''
        type: string
      acceptance:
        description: 'Критерий приёмки: что именно должен показать отчёт'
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
timeout-minutes: 55
concurrency:
  group: "gh-aw-ghaw-research-${{ github.run_id }}"
  cancel-in-progress: false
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
    max-patch-files: 1
    title-prefix: "research: "
    allowed-files:
      - research/*.md
pre-agent-steps:
  - name: Код ветки claude/one в каталог src/ (только чтение; в PR не попадает) и рабочая ветка
    env:
      CARD_ID: ${{ github.event.inputs.card_id }}
    run: |
      set -euo pipefail
      git fetch -q --depth=1 origin claude/one
      mkdir -p src && git archive FETCH_HEAD | tar -x -C src
      echo 'src/' >> .git/info/exclude
      echo "src: $(find src -type f | wc -l) файлов, claude/one=$(git rev-parse FETCH_HEAD)"
      # create_pull_request отклоняет ветку, равную base (factory-gates)
      git checkout -q -b "research-${CARD_ID}"
      git config user.name 'ghaw-research'; git config user.email 'ghaw-research@users.noreply.github.com'
  - name: Python 3.12
    uses: actions/setup-python@v5
    with:
      python-version: '3.12'
  - name: Исследование - готовые LiteLLM proxy + mini-swe-agent (модель вне движка gemini-cli; 06.12 движок упёрся в суточную квоту Google и в политику оболочки)
    id: research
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
      CARD_ID: ${{ github.event.inputs.card_id }}
      Q_TEXT: ${{ github.event.inputs.question }}
      Q_PATHS: ${{ github.event.inputs.paths }}
      Q_ACCEPT: ${{ github.event.inputs.acceptance }}
    run: |
      set +e
      T="${RUNNER_TEMP:-/tmp}"; W=/tmp/ghaw-r; mkdir -p "$W" /tmp/gh-aw/agent
      git fetch -q origin main && git show FETCH_HEAD:.github/litellm/config.yaml > "$W/litellm.yaml"
      python3 -m venv "$T/vl"; python3 -m venv "$T/vm"
      "$T/vl/bin/pip" install -q --disable-pip-version-check "litellm[proxy]==1.112.2" & p1=$!
      "$T/vm/bin/pip" install -q --disable-pip-version-check "mini-swe-agent==2.4.6" & p3=$!
      wait $p1; wait $p3
      git show FETCH_HEAD:.github/litellm/keys_filter.py > "$W/keys_filter.py"; "$T/vl/bin/python" -I "$W/keys_filter.py" "$W/litellm.yaml" || { echo "сбой трубы: конфиг ключей LiteLLM"; exit 1; }
      export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 16)"; echo "::add-mask::$LITELLM_MASTER_KEY"
      LITELLM_LOG=INFO nohup "$T/vl/bin/litellm" --config "$W/litellm.yaml" --host 127.0.0.1 --port 4000 > "$T/litellm.log" 2>&1 &
      for i in $(seq 1 60); do curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1 && { echo "litellm готов за $i c"; break; }; sleep 1; done
      export OPENAI_API_KEY="$LITELLM_MASTER_KEY" OPENAI_API_BASE=http://127.0.0.1:4000/v1
      mkdir -p research
      {
        echo "Ты исследователь. Рабочая папка (корень, cd не нужен) содержит каталог src/: код продукта ветки claude/one, ТОЛЬКО ЧТЕНИЕ. Интернет не нужен."
        echo "ID карточки: $CARD_ID"; echo "Вопрос: $Q_TEXT"; echo "Пути для чтения (внутри src/): $Q_PATHS"; echo "Критерий приёмки: $Q_ACCEPT"
        echo
        echo "Файлы большие: читай через grep -n и sed -n 'N,Mp', не cat целиком. Найди ответ только по коду и данным в src/."
        echo "Запиши ровно один файл research/$CARD_ID.md (каталог research/ уже есть в корне, не в src/). Заголовки второго уровня дословно:"
        echo "## Вопрос (одним абзацем) / ## Ответ (по критерию приёмки: что выполнено, что нет) / ## Доказательства (список: факт и путь в обратных кавычках с номером строки, например \`echo_sync/x.py:120\`, либо команда в обратных кавычках; только пути, которые ты открыл; без префикса src/) / ## Числа (КАЖДАЯ строка, где есть хоть одна цифра, обязана содержать слово 'источник:' с двоеточием, формат строки: - <что>: <число>; источник: <путь:строка или команда>; иначе проверяющий отклонит отчёт; нет данных - пиши 'не знаю'; если чисел нет, пиши 'чисел нет' без цифр) / ## Что не удалось / ## Итог (одна строка: первое слово строго одно из сделано, не_сделано, нужен_телефон, нужен_владелец - по критерию приёмки; дальше тире и причина)."
        echo "Нельзя выдумывать пути, номера строк и числа; нельзя цитировать слова владельца; нельзя писать ключи и токены. Проверяющий откроет каждый путь и номер строки."
        echo "Другие файлы не создавай и не меняй. Когда файл записан, отправь итог командой: echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"
      } > "$W/task.txt"
      MSWEA_CONFIGURED=true MSWEA_COST_TRACKING=ignore_errors PAGER=cat timeout 2400 "$T/vm/bin/mini" -c mini_textbased.yaml \
        -c agent.step_limit=150 -c agent.cost_limit=0 -c model.cost_tracking=ignore_errors -y --exit-immediately -o "$W/traj.json" \
        --model-class litellm_textbased -m openai/coder -c model.model_kwargs.custom_llm_provider=openai \
        -c model.model_kwargs.api_base=http://127.0.0.1:4000/v1 -c model.model_kwargs.drop_params=true -c model.model_kwargs.timeout=300 \
        -t "$(cat "$W/task.txt")" > "$W/mini.log" 2>&1; echo "mini rc=$?"; tail -n 8 "$W/mini.log"
      python3 -I -c 'import json,sys;j=json.load(open(sys.argv[1]));i=j.get("info") or {};print("mini: запросов",(i.get("model_stats") or {}).get("api_calls"),"итог",i.get("exit_status"))' "$W/traj.json" 2>/dev/null || true
      grep -oE 'RateLimitError|ServiceUnavailableError|Timeout' "$T/litellm.log" 2>/dev/null | sort | uniq -c | sed 's/^/litellm-stat /'
      pkill -f "litellm --config" || true
      find src -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null
      OK=0; [ -s "research/$CARD_ID.md" ] && OK=1
      if [ $OK = 1 ]; then git add "research/$CARD_ID.md" && git commit -q -m "$CARD_ID" ; fi
      echo "report=$OK"
      {
        echo "#!/bin/bash"; echo "set -u"
        if [ $OK = 1 ]; then
          printf '%s\n' "safeoutputs create_pull_request '{\"title\":\"$CARD_ID\",\"body\":\"Исследование $CARD_ID: отчёт research/$CARD_ID.md. Проверка путей и чисел идёт в задании следом.\",\"branch\":\"research-$CARD_ID\"}'"
        else
          echo "safeoutputs report_incomplete '{\"reason\":\"mini-swe-agent не записал research/$CARD_ID.md\"}'"
        fi
        echo "echo '{\"type\":\"result\",\"status\":\"success\",\"stats\":{}}'"
      } > /tmp/gh-aw/agent/harness.sh
      chmod +x /tmp/gh-aw/agent/harness.sh
post-steps:
  - name: Проверяющий отчёта (без модели)
    env:
      CARD_ID: ${{ github.event.inputs.card_id }}
    run: |
      python3 -I - <<'PY'
      import os, re, sys
      cid = os.environ["CARD_ID"]
      out = []
      def verdict(ok):
          line = "research-verdict " + cid + " " + ("OK" if ok else "FAIL") + ("" if ok else ": " + "; ".join(out))
          print(line)
          with open(os.environ.get("GITHUB_STEP_SUMMARY", "/dev/null"), "a", encoding="utf-8") as f: f.write(line + "\n")
          sys.exit(0 if ok else 1)
      if not re.fullmatch(r"[\w.-]{1,40}", cid): out.append("плохой ID"); verdict(False)   # \w - и кириллица (С5, Н1)
      p = "research/" + cid + ".md"
      if not os.path.isfile(p): out.append("нет файла " + p); verdict(False)
      t = open(p, encoding="utf-8").read()
      parts = re.split(r"^## +(.+?)\s*$", t, flags=re.M)
      secs = {parts[i].strip().lower(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}
      def sec(n):
          k = [h for h in secs if h.startswith(n)]
          return secs[k[0]] if k else None
      for n in ("вопрос", "ответ", "доказательства", "числа"):
          s = sec(n)
          if s is None or len(s.strip()) < 15: out.append("нет раздела или пуст: " + n)
      # машиночитаемый итог по критерию приёмки - его читает отметка строки (одно слово из списка)
      it = (sec("итог") or "").strip().split()
      if not it or it[0].strip(".,:;-—") not in ("сделано", "не_сделано", "нужен_телефон", "нужен_владелец"): out.append("раздел Итог: первое слово не из списка сделано/не_сделано/нужен_телефон/нужен_владелец")
      s = sec("числа") or ""
      for ln in s.splitlines():
          if re.search(r"\d", ln) and not re.search(r"источник:|не знаю", ln, re.I): out.append("число без источника: " + ln.strip()[:70])
      spans = re.findall(r"`([^`\n]+)`", t)
      ev = sec("доказательства") or ""
      if not re.search(r"`[^`\n]+`", ev): out.append("в доказательствах нет ни пути, ни команды в обратных кавычках")
      pathre = re.compile(r"^(?:\./)?([\w.\-]+(?:/[\w.\-]+)+|[\w\-]+\.(?:py|md|yml|yaml|json|txt|sh|toml|cfg|js|ts|jsonl))(?::(\d+)(?:-(\d+))?)?$")
      checked = 0
      for sp in spans:
          m = pathre.match(sp.strip())
          if not m or sp.startswith(("http", "run:")): continue
          rel = m.group(1); found = [q for q in (rel, "src/" + rel) if os.path.isfile(q) or os.path.isdir(q)]
          checked += 1
          if not found: out.append("путь не найден: " + sp); continue
          if m.group(2) and os.path.isfile(found[0]):
              n = sum(1 for _ in open(found[0], encoding="utf-8", errors="replace"))
              hi = int(m.group(3) or m.group(2))
              if hi > n: out.append("строка за концом файла: " + sp + " (в файле " + str(n) + ")")
      if checked == 0: out.append("нет ни одного проверяемого пути")
      print("проверено путей:", checked)
      verdict(not out)
      PY
---

# GHAW Research

Основа: готовый `weekly-research` githubnext/agentics, запуск по карточке. Исследование делает готовый mini-swe-agent через LiteLLM (шаг pre-agent), PR пишет скрипт без модели; движок gemini-cli модель не вызывает. Проверяющий отчёта - post-steps.
