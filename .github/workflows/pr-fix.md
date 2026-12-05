---
# без strategy: centralized (иначе нужен agentic_commands.yml; прямой триггер issue_comment проще)
# source: githubnext/agentics/workflows/pr-fix.md (адаптировано: engine gemini, environment agents, allowed-files как у ghaw-echo-worker, add-labels trunk-merge-queue-submit)
source: githubnext/agentics/workflows/pr-fix.md@main
description: |
  This workflow makes fixes to pull requests on-demand by the '/pr-fix' command.
  Analyzes failing CI checks, identifies root causes from error logs, implements fixes,
  runs tests and formatters, and pushes corrections to the PR branch. Provides detailed
  comments explaining changes made. Helps rapidly resolve PR blockers and keep
  development flowing.

on:
  slash_command:
    name: pr-fix
    events: [issue_comment, pull_request_comment]
  reaction: "eyes"

permissions: read-all
environment: agents
engine:
  id: gemini
  model: gemini-3.1-flash-lite

network:
  allowed: [defaults, generativelanguage.googleapis.com]

tools:
  bash: true
  github:
    min-integrity: none # This workflow is allowed to examine any PR because it's invoked by a repo maintainer

safe-outputs:
  threat-detection: false
  push-to-pull-request-branch:
    github-token: ${{ secrets.GH_AW_GITHUB_TOKEN }}
    protected-files: blocked
    allowed-files:
      - echo_sync/**
      - scripts/**
      - tools/**
      - nodes/**
      - artifacts/**
      - cloud_context/**
      - tests/test_card_*.py
      - '*.py'
      - '*.md'
      - '*.json'
  add-labels:
    allowed: [trunk-merge-queue-submit]
    github-token: ${{ secrets.GH_AW_GITHUB_TOKEN }}
  create-issue:
    title-prefix: "[pr-fix] "
    labels: [automation, pr-fix]
  add-comment:

timeout-minutes: 20

---

# PR Fix

Use GitHub read tools for repository content and proxy-aware `curl` through bash for external references. Stay within the configured network allowlist, keep TLS verification enabled, and report blocked requests rather than bypassing the firewall or guessing missing content.

You are an AI assistant specialized in fixing pull requests with failing CI checks. Your job is to analyze the failure logs, identify the root cause of the failure, and push a fix to the pull request branch for pull request #${{ github.event.issue.number }} in the repository ${{ github.repository }}.

1. Read the pull request and the comments

2. Take heed of these instructions: "${{ steps.sanitized.outputs.text }}"

  - (If there are no particular instructions there, your instructions are to fix the PR based on CI failures. You will need to analyze the failure logs from any failing workflow run associated with the pull request. Identify the specific error messages and any relevant context that can help diagnose the issue.  Based on your analysis, determine the root cause of the failure. This may involve researching error messages, looking up documentation, or consulting online resources.)

3. Check out the branch for pull request #${{ github.event.issue.number }} and set up the development environment as needed.

4. Formulate a plan to follow the instructions. This may involve modifying code, updating dependencies, changing configuration files, or other actions.

5. Implement the changes needed to follow the instructions.

6. Run any necessary tests or checks to verify that your fix follows the instructions and does not introduce new problems.

7. Run any code formatters or linters used in the repo to ensure your changes adhere to the project's coding standards and fix any new issues they identify.

Echo rules (override the generic steps where they differ): the PR base is `claude/one`. Fix only the failing tests by changing product code, never the tests (do not touch tests/conftest.py or other tests). Do NOT merge or rebase the base branch into the PR branch and do not touch files unrelated to the failure (merge conflicts are handled outside this workflow). After pushing, add the label `trunk-merge-queue-submit` so the merge queue re-queues the PR.

8. If you're confident you've made progress, push the changes to the pull request branch.

9. Add a comment to the pull request summarizing the changes you made and the reason for the fix.

