---
name: GHAW Echo Worker
description: Worker очереди gh-aw для claude/one - ступень 0 (patch без модели), ступень 1 aider-worker, PR на claude/one пишет скрипт без модели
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
    max-patch-files: 20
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
      fs.writeFileSync("/tmp/gh-aw/agent/card.json", JSON.stringify({ claim_handle: a.claims[0].handle, card_id: w.card_id, title: w.title, order: w.order || 0 }));
      let patch = "";
      if (w.patch_b64) patch = Buffer.from(w.patch_b64, "base64").toString("utf8");
      else if (w.patch_path) { try { sh("git fetch -q origin factory-gates"); patch = cp.execSync(`git show FETCH_HEAD:${w.patch_path}`, { maxBuffer: 64 << 20 }).toString("utf8"); } catch (e) { patch = ""; } }
      let ok = false;
      if (patch) {
        fs.writeFileSync("/tmp/card.patch", patch);
        try { sh(`git checkout -q -b ghaw/${w.card_id}`); sh("git apply --index --3way /tmp/card.patch");
          sh(`git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "${w.card_id}: ${w.title.replace(/"/g, "")}"`); ok = true; } catch (e) { sh("git reset -q --hard HEAD"); sh("git checkout -q -"); }
      }
      const base = cp.execSync("git rev-parse HEAD").toString().trim();
      const o = process.env.GITHUB_OUTPUT;
      fs.appendFileSync(o, `need_aider=${ok ? "" : "1"}\nbase_sha=${base}\ncard=${JSON.stringify(card)}\n`);
      fs.appendFileSync(o, `hint<<GHAW_EOF\n${patch}\nGHAW_EOF\n`);
      JS
  - name: Stage 1 - aider-worker (only when stage 0 did not apply)
    id: aider
    if: steps.stage0.outputs.need_aider == '1'
    uses: ddotdanyaa/echo-u1-ci-mirror/.github/actions/aider-worker@main
    env:
      GIGACHAT_API_KEY: ${{ secrets.GIGACHAT_API_KEY }}
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GEMINI_API_KEY_2: ${{ secrets.GEMINI_API_KEY_2 }}
      OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
      COHERE_API_KEY: ${{ secrets.COHERE_API_KEY }}
    with:
      card: ${{ steps.stage0.outputs.card }}
      target: claude/one
      base_sha: ${{ steps.stage0.outputs.base_sha }}
      hint_patch: ${{ steps.stage0.outputs.hint }}
  - name: Stage 1b - commit aider result on the PR branch
    if: steps.stage0.outputs.need_aider == '1'
    env:
      AIDER_STATUS: ${{ steps.aider.outputs.status }}
    run: |
      set -e
      id=$(python3 -c 'import json;print(json.load(open("/tmp/gh-aw/agent/card.json"))["card_id"])')
      if [ "$AIDER_STATUS" = ready ] && git checkout -q -b "ghaw/$id" && git apply --index --3way "$GITHUB_WORKSPACE/_out/$id.patch"; then
        git -c user.name=ghaw-worker -c user.email=ghaw@users.noreply.github.com commit -q -m "$id: aider-worker"
        cp "$GITHUB_WORKSPACE/_out/$id.json" /tmp/gh-aw/agent/aider_meta.json 2>/dev/null || true
      else
        python3 -c 'import json;p="/tmp/gh-aw/agent/card.json";c=json.load(open(p));c["failed"]=True;json.dump(c,open(p,"w"))'
      fi
  - name: Stage 2 - harness without a model (writes the PR and finishes the claim)
    run: |
      python3 -I - <<'PY'
      import json, shlex, base64, subprocess, os
      c = json.load(open("/tmp/gh-aw/agent/card.json"))
      fin = lambda outcome: "work-queue work_queue_claim_finish " + shlex.quote(json.dumps({"claim_handle": c["claim_handle"], "outcome": outcome}))
      lines = ["#!/bin/bash", "set -u"]
      if c.get("failed"):
          lines.append(fin("failed"))
      else:
          files = subprocess.run(["git", "diff", "--name-only", "HEAD~1", "HEAD"], capture_output=True, text=True).stdout.split()
          meta = {}
          try: meta = json.load(open("/tmp/gh-aw/agent/aider_meta.json"))
          except Exception: pass
          meta.update({"id": c["card_id"], "order": c.get("order", 0)})
          meta.setdefault("affected_tests", [f for f in files if f.startswith("tests/") and f.endswith(".py")])
          body = c["title"] + "\n\nMETA " + base64.b64encode(json.dumps(meta, ensure_ascii=False).encode()).decode()
          pr = {"title": c["card_id"] + ": " + c["title"], "body": body, "branch": "ghaw/" + c["card_id"]}
          lines.append("safeoutputs create_pull_request " + shlex.quote(json.dumps(pr, ensure_ascii=False)))
          lines.append(fin("completed"))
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
timeout-minutes: 30
strict: true
---

# Worker

The harness script performs all actions; no model decision is required.
