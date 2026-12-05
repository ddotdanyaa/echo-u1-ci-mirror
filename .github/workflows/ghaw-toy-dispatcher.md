---
name: GHAW Toy Dispatcher
description: Кладёт карточку игрушки в очередь gh-aw и просит у планировщика одного воркера
on:
  workflow_dispatch:
    inputs:
      card_id:
        description: ID карточки (GHAW-n)
        required: true
        type: string
      title:
        description: заголовок PR после ID
        required: true
        type: string
      patch_b64:
        description: unified diff правки в base64 (пусто - карточка без патча, делает aider-worker)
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
network:
  allowed: [defaults, generativelanguage.googleapis.com]
tools:
  work-queue: true
safe-outputs:
  threat-detection: false
  dispatch-workflow:
    workflows: [ghaw-toy-worker]
    target-ref: ${{ github.event.repository.default_branch }}
    max: 2
steps:
  - name: Stage card as Work and one bounded dispatch
    uses: actions/github-script@v9.0.0
    with:
      script: |
        const path = require("node:path");
        const { stagePlanIntents } = require(path.join(process.env.RUNNER_TEMP, "gh-aw/actions/work_queue_intents.cjs"));
        const i = context.payload.inputs;
        const plan = { version: 1, nodes: [{
          graph_id: `ghaw:${i.card_id}:${context.runId}`, node_key: "card", pool: "default", priority: 1, worker_profile: "ghaw-toy-worker",
          payload: { card_id: i.card_id, title: i.title, patch_b64: i.patch_b64 || "", description: i.description || "", test_strategy: i.test_strategy || "",
            resource_scope: { version: 1, resources: [{ host: "github.com", repository: `${context.repo.owner}/${context.repo.repo}`, repository_id: String(context.payload.repository.id) }] },
            effect_contract: { version: 1, outputs: [{ type: "create_pull_request", min: 1, max: 1 }] } },
          depends_on: [] }],
          dispatch: { pool: "default", max_claims: 2, max_dispatches: 2 } };
        stagePlanIntents(path.join(process.env.RUNNER_TEMP, "gh-aw/safeoutputs/work-queue/work-queue.intents.jsonl"), plan);
timeout-minutes: 10
strict: true
---

# Toy dispatcher

The trusted preparation step staged exactly one `submit` followed by one bounded `dispatch_next`.
Read and explain the snapshot only with `work_queue_read` (`{"pool":"default","limit":8}`). Do not submit,
dispatch, edit intent files, reconstruct the plan, or call `noop` / `report_incomplete`.
