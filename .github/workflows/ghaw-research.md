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
  model: gemini-3.5-flash-lite
timeout-minutes: 55
concurrency:
  group: "gh-aw-ghaw-research-${{ github.run_id }}"
  cancel-in-progress: false
checkout:
  ref: factory-gates
  fetch-depth: 1
network: defaults
tools:
  edit:
  bash: ["cat", "ls", "find", "grep", "head", "tail", "wc", "sed", "awk", "sort", "uniq", "git status", "git add", "git commit", "safeoutputs"]
  github:
    toolsets: [repos, pull_requests, actions]
    min-integrity: none
safe-outputs:
  threat-detection: false
  require-agent-success: true
  create-pull-request:
    base-branch: factory-gates
    draft: false
    protected-files: blocked
    fallback-as-issue: false
    max-patch-files: 1
    title-prefix: "research: "
    allowed-files:
      - research/*.md
pre-agent-steps:
  - name: Код ветки claude/one в каталог src/ (только чтение; в PR не попадает)
    env:
      CARD_ID: ${{ github.event.inputs.card_id }}
    run: |
      set -euo pipefail
      git fetch -q --depth=1 origin claude/one
      mkdir -p src && git archive FETCH_HEAD | tar -x -C src
      echo 'src/' >> .git/info/exclude
      echo "src: $(find src -type f | wc -l) файлов, claude/one=$(git rev-parse FETCH_HEAD)"
      # create_pull_request отклоняет ветку, равную base (factory-gates): рабочая ветка создаётся до агента, git checkout для модели закрыт политикой gemini-cli
      git checkout -q -b "research-${CARD_ID}"
      git config user.name 'ghaw-research'; git config user.email 'ghaw-research@users.noreply.github.com'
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
      if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", cid): out.append("плохой ID"); verdict(False)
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

Основа: готовый workflow `weekly-research` из githubnext/agentics (описание, наборы инструментов github, правило «отчёт с журналом запросов»). Здесь он запускается по карточке, а не по расписанию, и пишет файл отчёта вместо обсуждения.

## Карточка

- ID: `${{ github.event.inputs.card_id }}`
- Вопрос: ${{ github.event.inputs.question }}
- Пути для чтения (в каталоге `src/`, это код ветки claude/one): ${{ github.event.inputs.paths }}
- Критерий приёмки: ${{ github.event.inputs.acceptance }}

## Задание

Ответь на вопрос карточки только по данным репозитория: файлы в каталоге `src/`, журналы запусков Actions, список и итоги PR репозитория `${{ github.repository }}` (инструменты github). Интернет не нужен. Контекст у тебя большой (около миллиона токенов): читай файлы целиком, а не по куску. Файлы каталога `src/` читай командой `cat src/<путь>` (инструмент read_file их не видит: каталог исключён из git); список - `find src -name "*.py"`, поиск - `grep -rn`.

Напиши ровно один файл `research/${{ github.event.inputs.card_id }}.md` (инструмент правки файлов; каталог `research/` создай). Другие файлы не меняй. Структура файла, заголовки второго уровня дословно:

- `## Вопрос` - вопрос карточки своими словами, одним абзацем.
- `## Ответ` - ответ на критерий приёмки: что выполнено, что нет, решение по каждому пункту, если карточка их перечисляет.
- `## Доказательства` - список. Каждый пункт - факт и ссылка: путь файла в обратных кавычках с номером строки, например `echo_sync/x.py:120`, либо команда в обратных кавычках, которую ты выполнил. Указывай только пути, которые ты открыл и которые существуют; пути с каталога `src/` пиши без префикса `src/`.
- `## Числа` - каждая строка с числом заканчивается `источник: <путь, команда или номер запуска>`; если числа нет в данных, пиши «не знаю» и не оценивай на глаз.
- `## Что не удалось` - что критерий требует, а данных в репозитории нет (например, записей звонков).

Правила: нельзя выдумывать пути, номера строк и числа; нельзя цитировать слова владельца; нельзя писать ключи и токены. Проверяющий без модели после тебя откроет каждый путь и каждый номер строки: любой несуществующий путь или число без источника отклонят весь отчёт.

Когда файл записан, выполни `git add research/<ID>.md` и `git commit -m <ID>`. Ветка `research-<ID>` уже создана и выбрана, имя автора git задано: не вызывай `git checkout`, `git branch`, `git config`. Затем вызови `create_pull_request` командой оболочки `safeoutputs create_pull_request '{"title":"<ID>","body":"<3 строки>"}'` (заголовок `${{ github.event.inputs.card_id }}`, тело - ответ в 3 строки).
