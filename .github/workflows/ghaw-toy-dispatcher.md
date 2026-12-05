---
name: GHAW Toy Dispatcher
description: "Событийный диспетчер очереди gh-aw (пулы toy и echo) - просит у планировщика запустить следующие задачи (work_queue_dispatch_next), модель не нужна. Подачу задач делает оператор очереди (submit-graph)."
on:
  workflow_dispatch:
  workflow_run:
    workflows: ["GHAW Toy Worker", "GHAW Echo Worker"]
    types: [completed]
    branches: [main]
  bots: ["github-actions[bot]"]
permissions:
  contents: read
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
        for (const pool of ["toy", "echo"]) stageIntent(file, { version: INTENT_VERSION, intent_id: `intent:${crypto.randomUUID()}`, kind: "dispatch_next", parameters: { pool, max_claims: 20, max_dispatches: 20 } });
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
