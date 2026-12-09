---
name: GHAW Testwriter
run-name: "GHAW Testwriter ${{ inputs.row }}"   # строки пачки в названии прогона: подача (autofeed) не раздаёт их второй раз, пока пачка в пути
description: Писатель охранных тестов строк бэклога - копия ghaw-research (mini-swe-agent через LiteLLM, harness без модели, PR в factory-gates); задание - тест verify/tests/verify/<кат>/test_v_<ID>.py, проверка - красный на claude/one по assert
on:
  workflow_dispatch:
    inputs:
      row:
        description: 'одна или несколько единиц через пробел (до K, K - .github/ghaw/batch_k): ID строки из NEEDTEST (новый тест, например U94.6) или ID=n:v (перепись ESCALATE)'
        required: true
        type: string
      rewrite:
        description: 'совместимость: если row - одна единица без = и это поле непусто, то перепись этой строки; "<n>:<v>" - переписать существующий тест строки (ESCALATE): n - номер переписи, v - последняя мёртвая версия карточки (улики ev-ROW-<строка>.v1..v)'
        required: false
        type: string
        default: ''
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
    max: 3   # fac-189: до K PR за прогон (пачка из K разных строк); K - .github/ghaw/batch_k
    max-patch-files: 3
    title-prefix: "verify-test: "
    allowed-files:
      - 'verify/tests/verify/**/test_v_*.py'
      - 'intake/testwriter/*.fail.json'
      - 'intake/testwriter/*.rw.json'
pre-agent-steps:
  - name: Дерево claude/one с охранными тестами factory-gates (только недостающие файлы, как verify-rows) и строка бэклога
    env:
      ROW_ID: ${{ github.event.inputs.row }}
      REWRITE: ${{ github.event.inputs.rewrite }}
      GH_TOKEN: ${{ github.token }}
      GH_REPO: ${{ github.repository }}
    run: |
      set -euo pipefail
      # fac-189: до K единиц за прогон (K - .github/ghaw/batch_k на main); единица: ID (новый тест) или ID=n:v (перепись). Дерево claude/one - один раз, каталог /tmp/tw/<KEY>/ - на единицу
      set -- $ROW_ID
      [ $# -ge 1 ] || { echo "пустой вход row"; exit 1; }
      # совместимость: одна единица без = и непустой rewrite - перепись этой строки
      if [ $# -eq 1 ] && [ -n "$REWRITE" ]; then case "$1" in *=*) ;; *) set -- "$1=$REWRITE";; esac; fi
      git fetch -q --depth=1 origin claude/one
      git archive -o /tmp/one.tar FETCH_HEAD && mkdir -p one && tar -x -f /tmp/one.tar -C one
      echo "claude/one=$(git rev-parse FETCH_HEAD)" | tee /tmp/tw_sha.txt
      (cd verify && find tests -type f -name '*.py' | sort) | while read -r f; do [ -e "one/$f" ] || { mkdir -p "one/$(dirname "$f")"; cp "verify/$f" "one/$f"; }; done
      printf 'one/\n' >> .git/info/exclude
      git config user.name 'ghaw-testwriter'; git config user.email 'ghaw-testwriter@users.noreply.github.com'
      git rev-parse HEAD > /tmp/tw_base.txt
      mkdir -p /tmp/tw; : > /tmp/tw_items.txt
      for u in "$@"; do
        ID=${u%%=*}; RW=""; case "$u" in *=*) RW=${u#*=};; esac
        python3 -I -c 'import re,sys;sys.exit(0 if re.fullmatch(r"[\w.-]{1,40}", sys.argv[1]) and re.fullmatch(r"(\d{1,2}:\d{1,3})?", sys.argv[2]) else 1)' "$ID" "$RW" || { echo "пропуск: плохая единица $u"; continue; }
        KEY=$(python3 -I -c 'import re,sys;print(re.sub(r"[^\w]+","_",sys.argv[1]).strip("_"))' "$ID")   # кириллица остаётся (С5 -> test_v_С5.py)
        D=/tmp/tw/$KEY
        [ -e "$D" ] && { echo "пропуск: $ID повторяется во входе"; continue; }
        mkdir -p "$D/ev"
        awk -v id="## ROW-$ID " 'index($0,id)==1{f=1} f&&/^## ROW-/&&index($0,id)!=1{exit} f' intake/backlog_echo_open.md > "$D/row.md"
        [ -s "$D/row.md" ] || { echo "пропуск: строки $ID нет в intake/backlog_echo_open.md"; rm -rf "$D"; continue; }
        if [ -z "$RW" ] && ls verify/tests/verify/*/test_v_$KEY.py >/dev/null 2>&1; then echo "пропуск: тест test_v_$KEY.py уже есть в factory-gates"; rm -rf "$D"; continue; fi
        # перепись (ESCALATE, 08.12): 3 версии карточки по этому тесту не стали зелёными правкой кода продукта. Старый тест - образец того,
        # чего не делать; улики - артефакты исполнителя ev-ROW-<строка>.v<k> (что сделали Aider/mini и как падал тест), если они есть
        if [ -n "$RW" ]; then
          OLD=$(ls verify/tests/verify/*/test_v_$KEY.py 2>/dev/null | head -1)
          [ -n "$OLD" ] || { echo "пропуск: перепись $ID: теста test_v_$KEY.py нет"; rm -rf "$D"; continue; }
          cp "$OLD" "$D/old_test.py"; echo "${OLD#verify/}" > "$D/old_test_path.txt"
          V=${RW#*:}
          for k in $(seq 1 "$V"); do
            id=$(gh api "repos/$GH_REPO/actions/artifacts?name=ev-ROW-$ID.v$k&per_page=1" --jq '.artifacts[0].id // empty' 2>/dev/null || true)
            [ -n "$id" ] && gh api "repos/$GH_REPO/actions/artifacts/$id/zip" > "$D/ev/$k.zip" 2>/dev/null && (cd "$D/ev" && unzip -o -q "$k.zip" -d "v$k") || true
          done
          find "$D/ev" -type f ! -name '*.zip' -exec cat {} + 2>/dev/null | tail -c 12000 > "$D/evidence.txt" || true
          echo "перепись $RW: старый тест $OLD, улик $(wc -c < "$D/evidence.txt") байт"
        fi
        # отчёт исследования строки «не код» с итогом не_сделано (ghaw-research, слит автоподачей): что именно не выполнено и где в коде
        [ -f "research/$ID.md" ] && cp "research/$ID.md" "$D/research.md" && echo "есть исследование research/$ID.md"
        cp -a one "$D/one"   # своё дерево на единицу (как worktree у исполнителя): mini правит только его
        echo "$ID $KEY $RW" >> /tmp/tw_items.txt
        echo "единица принята: $ID (ключ $KEY${RW:+, перепись $RW})"
      done
      [ -s /tmp/tw_items.txt ] || { echo "ни одной живой единицы во входе: $ROW_ID"; exit 1; }
      echo "единиц в работе: $(wc -l < /tmp/tw_items.txt)"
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
    run: |
      set +e
      T="${RUNNER_TEMP:-/tmp}"; W=/tmp/ghaw-t; mkdir -p "$W" /tmp/gh-aw/agent
      ROOT=$(pwd)
      git fetch -q origin main && git show FETCH_HEAD:.github/litellm/config.yaml > "$W/litellm.yaml"
      python3 -m venv "$T/vl"; python3 -m venv "$T/vm"; python3 -m venv "$T/vp"
      "$T/vl/bin/pip" install -q --disable-pip-version-check "litellm[proxy]==1.112.2" & p1=$!
      "$T/vm/bin/pip" install -q --disable-pip-version-check "mini-swe-agent==2.4.6" & p3=$!
      # pytest и pytest-timeout - из требований продукта
      "$T/vp/bin/pip" install -q --disable-pip-version-check -r one/.echo/requirements.txt > "$W/pipp.txt" 2>&1 & p4=$!
      wait $p1 && wait $p3 && wait $p4 || { tail -n 5 "$W/pipp.txt"; echo "сбой трубы: установка пакетов не прошла - строки не сожжены"; exit 1; }
      git show FETCH_HEAD:.github/litellm/keys_filter.py > "$W/keys_filter.py"; "$T/vl/bin/python" -I "$W/keys_filter.py" "$W/litellm.yaml" || { echo "сбой трубы: конфиг ключей LiteLLM"; exit 1; }
      export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 16)"; echo "::add-mask::$LITELLM_MASTER_KEY"
      LITELLM_LOG=INFO nohup "$T/vl/bin/litellm" --config "$W/litellm.yaml" --host 127.0.0.1 --port 4000 > "$T/litellm.log" 2>&1 &
      disown   # иначе wait ждёт и прокси (08.12: 8 пачек из 8 висели 90 мин)
      for i in $(seq 1 60); do curl -fsS -m 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1 && { echo "litellm готов за $i c"; break; }; sleep 1; done
      export OPENAI_API_KEY="$LITELLM_MASTER_KEY" OPENAI_API_BASE=http://127.0.0.1:4000/v1
      export PATH="$T/vp/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
      DIRS=$(ls one/tests/verify | grep -v __pycache__ | tr '\n' ' ')
      # проверка без модели: один файл теста на чистом дереве claude/one (+ factory-gates), красный по assert, без skip/xfail;
      # прочие файлы модели в PR не идут. Аргументы: ключ и корень дерева единицы /tmp/tw/<KEY>/one
      cat > "$W/check.py" <<'PY'
      import glob, json, os, re, shutil, subprocess, sys
      import xml.etree.ElementTree as ET
      key = sys.argv[1]; root = sys.argv[2].rstrip("/")
      want = [p[len(root) + 1:] for p in glob.glob(root + "/tests/verify/*/test_v_%s.py" % key)]
      def out(ok, why, extra=""):
          if not ok: extra = "(проверка на чистом дереве claude/one, в нём только твой файл теста)\n" + extra
          print(json.dumps({"ok": ok, "reason": why, "detail": extra[-1800:], "file": want[0] if want else ""}, ensure_ascii=False)); sys.exit(0)
      if len(want) != 1: out(False, "no_file", "нет ровно одного файла tests/verify/<кат>/test_v_%s.py (найдено %d)" % (key, len(want)))
      src = open(root + "/" + want[0], encoding="utf-8").read()
      OLDT = os.path.join(os.path.dirname(root), "old_test.py")
      C = "/tmp/tw_clean_" + key; shutil.rmtree(C, ignore_errors=True); os.makedirs(C)
      subprocess.run(["tar", "-x", "-f", "/tmp/one.tar", "-C", C], check=True)
      for d, _, fs in os.walk("verify/tests"):
          for f in fs:
              t = os.path.join(C, os.path.relpath(os.path.join(d, f), "verify"))
              if f.endswith(".py") and not os.path.exists(t): os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy(os.path.join(d, f), t)
      os.makedirs(os.path.dirname(os.path.join(C, want[0])), exist_ok=True); shutil.copy(root + "/" + want[0], os.path.join(C, want[0]))
      os.chdir(C)
      if re.search(r"pytest\.(mark\.)?(skip|xfail|importorskip)|\bxfail\b", src): out(False, "skip_xfail", "в файле skip/xfail/importorskip")
      # исполнитель правит только echo_sync/, tools/, tests/, cloud_context/bank/*.json|txt (diff_gate keep_path): тест на прочие файлы невыполним
      OUT = re.findall(r"""['"](?:\./)?((?:scripts|nodes|artifacts|\.github|_retired\w*)(?:/[\w./-]*)?|cloud_context/(?!bank/)[\w./-]+|[\w-]+\.md)['"]""", src)
      if OUT: out(False, "path_outside_tree", "тест требует файлы вне дерева, которое правит исполнитель (можно только echo_sync/, tools/, tests/, cloud_context/bank/*.json|txt): " + ", ".join(sorted(set(OUT))[:8]))
      if os.path.exists(OLDT) and re.sub(r"\s+", "", open(OLDT, encoding="utf-8").read()) == re.sub(r"\s+", "", src):
          out(False, "unchanged", "перепись: файл теста не изменился - нужен новый тест той же приёмки, выполнимый правкой кода продукта")
      J = "/tmp/tw_j_%s.xml" % key
      if os.path.exists(J): os.remove(J)
      r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--timeout=120", "--junitxml=" + J, want[0]], capture_output=True, text=True, timeout=900)
      tail = (r.stdout + r.stderr)[-1800:]
      try: rt = ET.parse(J).getroot()
      except Exception: out(False, "no_junit", tail)
      cases = list(rt.iter("testcase"))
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
              # тип ошибки - из message и строк «E », не из исходника теста в трассе (U249 09.12)
              errl = (f.get("message") or "") + "\n" + "\n".join(l for l in (f.text or "").splitlines() if l.startswith("E "))
              if BAD.search(errl): out(False, "not_assert", body[-1500:])
              if not re.search(r"AssertionError|^E +assert |assert ", body, re.M): out(False, "not_assert", body[-1500:])
      if fails == 0: out(False, "green_on_base", "все тесты зелёные на claude/one: охранный тест должен быть красным до правки продукта")
      out(True, "red_by_assert", "упало по assert: %d из %d" % (fails, len(cases)))
      PY
      # одна единица: свои задание, traj, mini.log, итог - в /tmp/tw/<KEY>/ ($1 ID, $2 KEY, $3 перепись или пусто)
      work_unit() {
        local ROW_ID=$1 KEY=$2 REWRITE=$3 U=/tmp/tw/$2
        {
          echo "Ты пишешь охранный тест (pytest) для строки бэклога. Рабочая папка (корень, cd не нужен) - код продукта ветки claude/one. Интернет не нужен."
          echo "Строка бэклога лежит в файле $U/row.md: прочитай её целиком (cat $U/row.md). ID строки: $ROW_ID. Нужная проверка - в поле приёмки («Acceptance», «Приёмка», «Готово, когда»)."
          [ -s "$U/research.md" ] && echo "По строке есть отчёт исследования $U/research.md (прочитай целиком): тест проверяет то, что в нём названо невыполненным, через указанные там функции и файлы."
          echo "Напиши ровно один новый файл tests/verify/<кат>/test_v_$KEY.py, где <кат> - один из существующих каталогов: $DIRS"
          echo "Выбери каталог по теме строки; посмотри 2-3 соседних файла test_v_*.py в нём и файл *_kit.py рядом (cat, grep -n) - возьми оттуда фикстуры и помощники и тот же стиль импорта."
          echo "Тест гонит НАСТОЯЩИЙ ControlledMedia или хост через те фикстуры и помощники (rig call и подобные), проверяет ПОВЕДЕНИЕ из приёмки строки (что звонок сказал или сделал), а не наличие строки кода и не текст исходника."
          echo "Тест обязан быть КРАСНЫМ на текущем коде и падать на assert поведения (AssertionError), а не на ImportError, NameError, AttributeError, TypeError или отсутствующей фикстуре. Не используй skip, xfail, importorskip."
          echo "Импортируй только то, что есть в дереве (проверь python -c 'import ...'). Других файлов не создавай и не меняй. Запусти свой тест: python -m pytest -x -q <файл> и убедись, что он падает на assert по смыслу приёмки."
          # база плохих тестов (123 ночных провала 08.12)
          echo "Тест потом сделает зелёным дешёвая модель правкой ТОЛЬКО файлов echo_sync/ и tools/ (и данных cloud_context/bank/*.json|txt). Поэтому тест НЕ требует файлов в scripts/, nodes/, artifacts/, cloud_context/reports/, .github/, в корне репозитория, отчётов .md, веток git, бэклога и workflow - такие тесты невыполнимы."
          echo "Проверяй поведение через существующие входы продукта (фикстуры кита, ControlledMedia, хост), а не наличие нового метода или атрибута с придуманным именем. Одно поведение приёмки - один тест; точный текст длинной фразы проверяй, только если приёмка задаёт его дословно; не требуй сразу десятки сценариев с порогом процента."
          if [ -s "$U/old_test.py" ]; then
            echo "Это ПЕРЕПИСЬ теста: прежний тест $(cat "$U/old_test_path.txt") (копия в $U/old_test.py, прочитай cat) три раза подряд не удалось сделать зелёным правкой кода продукта (Aider и mini-swe-agent)."
            [ -s "$U/evidence.txt" ] && echo "Улики этих попыток - $U/evidence.txt (cat): как падал тест, что пробовала модель, какие ворота отбили правку."
            echo "Найди, почему он невыполним или слишком широк (файлы вне echo_sync/ и tools/, придуманные имена, противоречие другим тестам, много поведений сразу), и ЗАМЕНИ содержимое этого же файла новым тестом той же приёмки, выполнимым правкой echo_sync/ и tools/. Новый тест должен отличаться от старого и падать на текущем коде по assert."
          fi
          echo "Когда файл готов, отправь итог командой: echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"
        } > "$U/task.txt"
        run_mini() {   # $1 - файл с текстом задания
          (cd "$U/one" && MSWEA_CONFIGURED=true MSWEA_COST_TRACKING=ignore_errors PAGER=cat timeout "${2:-1800}" "$T/vm/bin/mini" -c mini_textbased.yaml \
            -c agent.step_limit=120 -c agent.cost_limit=0 -c model.cost_tracking=ignore_errors -y --exit-immediately -o "$U/traj.json" \
            --model-class litellm_textbased -m openai/coder -c model.model_kwargs.custom_llm_provider=openai \
            -c model.model_kwargs.api_base=http://127.0.0.1:4000/v1 -c model.model_kwargs.drop_params=true -c model.model_kwargs.timeout=300 \
            -t "$(cat "$1")" > "$U/mini.log" 2>&1); local rc=$?; echo "mini rc=$rc"; tail -n 4 "$U/mini.log"; return $rc
        }
        local VERDICT='{"ok":false,"reason":"not_run"}' ATT=0 INFRA=0 STAT
        cp "$U/task.txt" "$U/task_cur.txt"
        while [ $ATT -lt 3 ]; do
          # срок TW_END общий (срез задания = ни одного PR): попытка не начинается без 5 мин запаса; срез первой - сбой трубы
          REM=$(( TW_END - $(date +%s) ))
          if [ $REM -lt 300 ]; then echo "срок пачки: осталось $REM c - новых попыток нет"; [ $ATT -gt 0 ] || INFRA=1; break; fi
          MT=$(( REM - 120 )); [ $MT -le 1800 ] || MT=1800
          ATT=$((ATT+1)); echo "== попытка $ATT (срок mini $MT c)"
          run_mini "$U/task_cur.txt" $MT; MRC=$?
          STAT=$(grep -cE 'RateLimitError|ServiceUnavailableError|InternalServerError|Timeout|APIConnectionError' "$T/litellm.log" 2>/dev/null)
          VERDICT=$("$T/vp/bin/python" -I "$W/check.py" "$KEY" "$U/one" 2>/dev/null || echo '{"ok":false,"reason":"checker_crash"}')
          echo "проверка: $VERDICT" | cut -c1-600
          python3 -I -c 'import json,sys;sys.exit(0 if json.loads(sys.argv[1])["ok"] else 1)' "$VERDICT" && break
          # сбой трубы не сжигает строку: ошибки litellm и нет файла, или mini снят сроком (rc 124) с нетронутым тестом (08.12: 72 из 72)
          if [ "${STAT:-0}" -gt 0 ] && python3 -I -c 'import json,sys;r=json.loads(sys.argv[1])["reason"];sys.exit(0 if r=="no_file" or (r=="unchanged" and sys.argv[2]=="124") else 1)' "$VERDICT" "$MRC"; then INFRA=1; echo "сбой трубы: litellm-ошибок $STAT, mini rc $MRC"; break; fi
          { cat "$U/task.txt"; echo; echo "Прошлая попытка отклонена проверкой: $(python3 -I -c 'import json,sys;d=json.loads(sys.argv[1]);print(d["reason"])' "$VERDICT")."
            python3 -I -c 'import json,sys;print(json.loads(sys.argv[1]).get("detail",""))' "$VERDICT"
            echo "Исправь файл tests/verify/<кат>/test_v_$KEY.py (или создай его, если его нет) и снова проверь: он должен падать на assert поведения. Других файлов не меняй."; } > "$U/task_cur.txt"
        done
        echo "$VERDICT" > "$U/verdict.json"; echo "$ATT $INFRA" > "$U/state.txt"
      }
      # все единицы параллельно (80 % времени - ожидание модели), один прокси LiteLLM
      TW_END=$(( $(date +%s) + 65*60 ))   # timeout-minutes задания 90: установка до этой строки + сдача PR после wait укладываются в остаток
      UNITS=""
      while read -r r k rw; do
        [ -n "$k" ] || continue
        ( work_unit "$r" "$k" "$rw" > "/tmp/tw/$k/unit.log" 2>&1 < /dev/null ) &
        UNITS="$UNITS $!"
      done < /tmp/tw_items.txt
      wait $UNITS   # только единицы, не прокси (как f8f939e8)
      while read -r r k rw; do [ -n "$k" ] || continue; echo "===== $r ($k) ====="; cat "/tmp/tw/$k/unit.log"; done < /tmp/tw_items.txt
      # счёт вызовов как у исполнителя (fac-185)
      grep -oE 'acompletion\(model=[^)]+\)[^"]{0,9}(200 OK|Exception( litellm\.[A-Za-z]+)?)|RateLimitError|ServiceUnavailableError|Timeout' "$T/litellm.log" 2>/dev/null | sort | uniq -c | sort -rn | head -14 | sed 's/^/litellm-stat /' || true
      python3 -I -c 'import re,sys,collections as C;c=C.Counter((t.group(1),"OK" if s.group(0)[0]=="2" else "Exception") for l in open(sys.argv[1],errors="replace") if "GigaChat" in l for s,t in [(re.search(r"200 OK|Exception",l),re.search(r"timestamp\W+[0-9-]+[T ](\d\d:\d\d)",l))] if s and t);[print("litellm-min",n,t,k) for (t,k),n in sorted(c.items())]' "$T/litellm.log" 2>/dev/null || true   # json_logs: время в поле timestamp (fac-185)
      pkill -f "litellm --config" || true
      # после wait - по очереди: ветка verify-<KEY> от исходного коммита, файл теста или учёт, коммит
      BASE=$(cat /tmp/tw_base.txt); : > /tmp/tw_pr.txt
      while read -r ROW_ID KEY REWRITE; do
        [ -n "$KEY" ] || continue
        U=/tmp/tw/$KEY
        VERDICT=$(cat "$U/verdict.json" 2>/dev/null || echo '{"ok":false,"reason":"not_run"}'); read -r ATT INFRA < "$U/state.txt" 2>/dev/null; ATT=${ATT:-0}; INFRA=${INFRA:-1}
        OK=0; python3 -I -c 'import json,sys;sys.exit(0 if json.loads(sys.argv[1])["ok"] else 1)' "$VERDICT" && OK=1
        REASON=$(python3 -I -c 'import json,sys;print(json.loads(sys.argv[1])["reason"])' "$VERDICT")
        echo "verdict $ROW_ID ok=$OK reason=$REASON attempts=$ATT infra=$INFRA" | tee -a "$GITHUB_STEP_SUMMARY"
        git checkout -q -f -B "verify-$KEY" "$BASE"
        MODE=none
        if [ $OK = 1 ]; then
          F=$(python3 -I -c 'import json,sys;print(json.loads(sys.argv[1])["file"])' "$VERDICT")
          mkdir -p "verify/$(dirname "$F")"; cp "$U/one/$F" "verify/$F"
          mkdir -p intake/testwriter
          # перепись: учёт в intake/testwriter/<KEY>.rw.json (автоподача считает версии заново после удачной)
          [ -n "$REWRITE" ] && python3 -I -c 'import json,sys;json.dump({"row":sys.argv[1],"n":int(sys.argv[2].split(":")[0]),"after_v":int(sys.argv[2].split(":")[1]),"ok":True},open("intake/testwriter/"+sys.argv[3]+".rw.json","w",encoding="utf-8"),ensure_ascii=False)' "$ROW_ID" "$REWRITE" "$KEY" && git add "intake/testwriter/$KEY.rw.json"
          git add "verify/$F" && git commit -q -m "verify: test_v_$KEY.py (писатель на claude/one $(cut -c1-19 /tmp/tw_sha.txt | cut -d= -f2), красный по assert${REWRITE:+, перепись $REWRITE})" && MODE=test
        elif [ -n "$REWRITE" ] && [ $INFRA = 0 ]; then
          # неудачная перепись считается (до 2 на строку), старый тест остаётся
          mkdir -p intake/testwriter
          python3 -I -c 'import json,sys;json.dump({"row":sys.argv[1],"n":int(sys.argv[2].split(":")[0]),"after_v":int(sys.argv[2].split(":")[1]),"ok":False,"reason":sys.argv[4]},open("intake/testwriter/"+sys.argv[3]+".rw.json","w",encoding="utf-8"),ensure_ascii=False)' "$ROW_ID" "$REWRITE" "$KEY" "$REASON"
          git add "intake/testwriter/$KEY.rw.json" && git commit -q -m "verify: перепись $ROW_ID не удалась ($REASON)" && MODE=triage
        elif [ $INFRA = 0 ]; then
          mkdir -p intake/testwriter
          python3 -I -c 'import json,sys;d=json.loads(sys.argv[1]);json.dump({"row":sys.argv[2],"reason":d["reason"],"attempts":int(sys.argv[3]),"detail":d.get("detail","")[-600:]},open("intake/testwriter/"+sys.argv[4]+".fail.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)' "$VERDICT" "$ROW_ID" "$ATT" "$KEY"
          git add "intake/testwriter/$KEY.fail.json" && git commit -q -m "verify: триаж $ROW_ID ($REASON после $ATT попыток)" && MODE=triage
        fi
        echo "mode=$MODE ($ROW_ID)"
        echo "$MODE|$ROW_ID|$KEY|$REASON|$ATT" >> /tmp/tw_pr.txt
      done < /tmp/tw_items.txt
      {
        echo "#!/bin/bash"; echo "set -u"
        NPR=0
        while IFS='|' read -r MODE ROW_ID KEY REASON ATT; do
          if [ "$MODE" = test ]; then
            echo "git checkout -q verify-$KEY"
            printf '%s\n' "safeoutputs create_pull_request '{\"title\":\"$ROW_ID\",\"body\":\"Охранный тест строки $ROW_ID: красный на claude/one по assert, проверено без модели.\",\"branch\":\"verify-$KEY\"}'"; NPR=$((NPR+1))
          elif [ "$MODE" = triage ]; then
            echo "git checkout -q verify-$KEY"
            printf '%s\n' "safeoutputs create_pull_request '{\"title\":\"$ROW_ID: триаж $REASON\",\"body\":\"Писатель теста не получил красный тест по assert за $ATT попыток: $REASON.\",\"branch\":\"verify-$KEY\"}'"; NPR=$((NPR+1))
          fi
        done < /tmp/tw_pr.txt
        [ $NPR -gt 0 ] || echo "safeoutputs report_incomplete '{\"reason\":\"сбой трубы (429 или тайм-аут), строки не сожжены\"}'"
        echo "echo '{\"type\":\"result\",\"status\":\"success\",\"stats\":{}}'"
      } > /tmp/gh-aw/agent/harness.sh
      chmod +x /tmp/gh-aw/agent/harness.sh
---

# GHAW Testwriter

Копия `ghaw-research` с другим заданием: mini-swe-agent через LiteLLM (группа coder) пишет охранный тест `test_v_<ID>.py` для строки бэклога; проверка до PR идёт без модели (красный по assert на вершине claude/one, один файл, без skip/xfail), до двух повторов с текстом ошибки; PR в factory-gates пишет скрипт без модели.
