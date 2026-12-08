---
name: GHAW Toy Dispatcher
description: "Событийный диспетчер очереди gh-aw (пулы toy и echo) - просит у планировщика запустить следующие задачи (work_queue_dispatch_next), модель не нужна. Подачу задач делает оператор очереди (submit-graph)."
on:
  workflow_dispatch:
  # страховка тянущей раздачи: когда пул echo стоит на пределе, исполнители не завершаются и не будят диспетчер - его будит расписание
  schedule:
    - cron: '*/10 * * * *'
  workflow_run:
    workflows: ["GHAW Toy Worker", "GHAW Echo Worker"]
    types: [completed]
    branches: [main]
  bots: ["github-actions[bot]"]
permissions:
  contents: read
  pull-requests: read
  actions: read
environment: agents
engine:
  id: gemini
  model: gemini-3-flash-preview
  command: /tmp/gh-aw/agent/harness.sh
network:
  allowed: [defaults, generativelanguage.googleapis.com]
tools:
  work-queue: true
safe-outputs:
  threat-detection: false
  dispatch-workflow:
    workflows: [ghaw-toy-worker, ghaw-echo-worker]
    target-ref: ${{ github.event.repository.default_branch }}
    max: 40
    github-token: ${{ secrets.GITHUB_TOKEN }}
steps:
  - name: Stage dispatch_next for pools toy and echo
    uses: actions/github-script@v9.0.0
    with:
      script: |
        const path = require("node:path"), fs = require("node:fs"), crypto = require("node:crypto");
        const { INTENT_VERSION, stageIntent } = require(path.join(process.env.RUNNER_TEMP, "gh-aw/actions/work_queue_intents.cjs"));
        const file = path.join(process.env.RUNNER_TEMP, "gh-aw/safeoutputs/work-queue/work-queue.intents.jsonl");
        // Тянущая раздача (канбан): пул echo получает исполнителей, пока PR в очереди Trunk плюс исполнители в пути меньше двух
        // полных волн проверки Trunk (пачка 8 x 3 пачки одновременно x 2; Testing Concurrency 3 с 06.12 08:00 UTC, пачка - 6 заданий
        // вместо 10 после 3 осколков в trunk-ci). Сверх этого PR часами стоят в очереди, а исполнители
        // занимают машины, нужные проверке Trunk (20 мест аккаунта). 06.12 06:30: 70 PR в очереди, 41 исполнитель в пути,
        // проверки Trunk ждали машину 2-10 мин, слито 8 в час. Предел считается из настроек Trunk, а не подбирается руками.
        const { owner, repo } = context.repo;
        const WIP = 8 * 3 * 2;
        let echo = 20;
        // fac-183: прогон исполнителя несёт пачку до K разных карточек и даёт до K PR; K - файл .github/ghaw/batch_k на main (его же читает подача)
        let K = 3;
        try { const f = await github.rest.repos.getContent({ owner, repo, path: ".github/ghaw/batch_k", ref: "main" }); K = Math.max(1, parseInt(Buffer.from(f.data.content, "base64").toString().trim(), 10) || 3); }
        catch (e) { core.warning(`batch_k не прочитан (${e.message}) - K=3`); }
        try {
          const prs = await github.paginate(github.rest.pulls.list, { owner, repo, state: "open", base: "claude/one", per_page: 100 });
          const queued = prs.filter(p => p.labels.some(l => l.name === "trunk-merge-queue-submit")).length;
          let inflight = 0;
          // pending не считается: у таких запусков PR уже есть, ждёт только итог gh-aw (задание conclusion идёт по одному на пул)
          for (const status of ["requested", "waiting", "queued", "in_progress"]) {
            const r = await github.rest.actions.listWorkflowRuns({ owner, repo, workflow_id: "ghaw-echo-worker.lock.yml", status, per_page: 1 });
            inflight += r.data.total_count;
          }
          // машины под завершение работы (07.12: исполнитель ждал машину 12 мин, проверки строк и Trunk стояли в той же очереди из 20):
          // пачка trunk-ci - 4 осколка одновременно, пачек в работе по длине очереди (8 PR в пачке, Testing Concurrency 3), +1 verify-rows/replay14;
          // минимум одна пачка - PR приходят от исполнителей в пути. То же правило - в autofeed (писатель тестов и R&D).
          const reserve = 1 + 4 * Math.min(3, Math.max(1, Math.ceil(queued / 8)));
          // fac-185 (пробы 08.12 ~20:00 UTC): GigaChat держит ~10 запросов/мин на машину и 20-25 на ключ на все машины; LiteLLM даёт машине rpm 2 на ключ -
          // машин с моделью (исполнители + писатель тестов) не больше .github/ghaw/model_machines на main (9 x 2 = 18 на ключ); то же в autofeed
          let MM = 20, tw = 0;
          try { const f = await github.rest.repos.getContent({ owner, repo, path: ".github/ghaw/model_machines", ref: "main" }); MM = Math.max(1, parseInt(Buffer.from(f.data.content, "base64").toString().trim(), 10) || 20); }
          catch (e) { core.warning(`model_machines не прочитан (${e.message}) - 20`); }
          for (const status of ["queued", "in_progress"]) {
            const r = await github.rest.actions.listWorkflowRuns({ owner, repo, workflow_id: "ghaw-testwriter.lock.yml", status, per_page: 1 });
            tw += r.data.total_count;
          }
          echo = Math.max(0, Math.min(Math.min(20 - reserve, MM - tw) - inflight, Math.floor((WIP - queued) / K) - inflight));   // машины - по прогонам; WIP Trunk - в карточках (PR): идущий прогон = до K PR
          core.info(`echo: машин с моделью до ${MM}, писателей ${tw}; PR в очереди Trunk ${queued}, исполнителей в пути ${inflight} (до ${K} PR каждый), запас машин Trunk+проверка ${reserve}, предел ${WIP} PR -> выдать ${echo}`);
        } catch (e) { core.warning(`подсчёт очереди Trunk не удался (${e.message}) - выдача как раньше`); }
        for (const [pool, n] of [["toy", 20], ["echo", echo]]) {
          if (n > 0) stageIntent(file, { version: INTENT_VERSION, intent_id: `intent:${crypto.randomUUID()}`, kind: "dispatch_next", parameters: { pool, max_claims: n, max_dispatches: n } });
        }
        fs.mkdirSync("/tmp/gh-aw/agent", { recursive: true });
        fs.writeFileSync("/tmp/gh-aw/agent/harness.sh", "#!/bin/bash\necho '{\"type\":\"result\",\"status\":\"success\",\"stats\":{}}'\n", { mode: 0o755 });
concurrency:
  group: ghaw-dispatcher
  cancel-in-progress: false
timeout-minutes: 10
strict: true
---

# Dispatcher

The trusted preparation step staged the dispatch requests. No model action is required.
