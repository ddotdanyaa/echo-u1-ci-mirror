#!/usr/bin/env bash
# Одна правка Aider (путь K). Вход: $1 - файл с текстом задачи (контракт карточки), $2 - тест карточки (pytest-аргументы),
# остальные - файлы для правки. Коммит делает задание, не Aider.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
task="${1:?файл задачи}"; test_args="${2:?тест карточки}"; shift 2
mkdir -p /tmp/aider
export OPENAI_API_KEY="${LITELLM_MASTER_KEY:?}"        # ключ прокси, не ключ провайдера
export OPENAI_API_BASE=http://127.0.0.1:4000/v1
export AIDER_TEST_CMD="python -m pytest -x -q ${test_args}"
python3 -m pip install --quiet "aider-chat==${AIDER_VERSION:?задать закреплённую версию}"
rc=0
aider --config "$here/aider/aider.conf.yml" \
  --yes-always --no-show-release-notes --no-auto-commits --auto-test \
  --message-file "$task" "$@" || rc=$?
git diff --check            # пробелы и маркеры слияния в дифф не пускаем
git status --porcelain | grep -E '(^|/)\.aider' && { echo "::error::Aider оставил свои файлы в дереве"; exit 1; } || true
exit "$rc"
