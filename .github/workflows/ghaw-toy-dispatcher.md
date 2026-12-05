---
name: GHAW Toy Dispatcher
description: Кладёт карточки (игрушка и ECHO) в очередь gh-aw и просит у планировщика воркеров; модель не нужна
on:
  workflow_dispatch:
    inputs:
      cards:
        description: JSON-массив карточек [{card_id,title,target,order,patch_b64?,patch_path?,card?}]
        required: false
        default: ""
        type: string
      card_id:
        description: ID одной карточки игрушки (GHAW-n), если cards пусто
        required: false
        default: ""
        type: string
      title:
        description: заголовок PR после ID
        required: false
        default: ""
        type: string
      patch_b64:
        description: unified diff в base64 (пусто - карточка без патча, делает aider-worker)
        required: false
        default: ""
        type: string
      description:
        description: описание карточки для aider-worker
        required: false
        default: ""
        type: string
      test_strategy:
        description: testStrategy карточки
        required: false
        default: ""
        type: string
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
    max: 20
steps:
  - name: Stage cards as Work and one bounded dispatch
    uses: actions/github-script@v9.0.0
    with:
      script: |
        const path = require("node:path"), fs = require("node:fs");
        const { stagePlanIntents } = require(path.join(process.env.RUNNER_TEMP, "gh-aw/actions/work_queue_intents.cjs"));
        const i = context.payload.inputs;
        const cards = i.cards ? JSON.parse(i.cards) : [{ card_id: i.card_id, title: i.title, target: "toy/one", patch_b64: i.patch_b64 || "", description: i.description || "", test_strategy: i.test_strategy || "" }];
        const scope = { version: 1, resources: [{ host: "github.com", repository: `${context.repo.owner}/${context.repo.repo}`, repository_id: String(context.payload.repository.id) }] };
        const plan = { version: 1, nodes: cards.map(c => ({
          graph_id: `ghaw:${c.card_id}:${context.runId}`, node_key: "card", pool: "default", priority: 1,
          worker_profile: c.target === "claude/one" ? "ghaw-echo-worker" : "ghaw-toy-worker",
          payload: Object.assign({}, c, { resource_scope: scope, effect_contract: { version: 1, outputs: [{ type: "create_pull_request", min: 1, max: 1 }] } }),
          depends_on: [] })),
          dispatch: { pool: "default", max_claims: cards.length, max_dispatches: cards.length } };
        stagePlanIntents(path.join(process.env.RUNNER_TEMP, "gh-aw/safeoutputs/work-queue/work-queue.intents.jsonl"), plan);
        fs.mkdirSync("/tmp/gh-aw/agent", { recursive: true });
        fs.writeFileSync("/tmp/gh-aw/agent/harness.sh", "#!/bin/bash\necho '{\"type\":\"result\",\"status\":\"success\",\"stats\":{}}'\n", { mode: 0o755 });
timeout-minutes: 10
strict: true
---

# Dispatcher

The trusted preparation step staged the plan. No model action is required.
