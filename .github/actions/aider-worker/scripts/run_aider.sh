#!/usr/bin/env bash
# Одна правка Aider (путь K). Вход: $1 - файл с текстом задачи (контракт карточки), $2 - тест карточки (pytest-аргументы),
# остальные - файлы и ключи Aider (--read ... файлы для правки). Коммит делает задание, не Aider.
# Свой venv для Aider + закреплённые pytest/ruff (одна версия со станком); прокси - из start_proxy.sh.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
T="${RUNNER_TEMP:-/tmp}"
task="${1:?файл задачи}"; test_args="${2:?тест карточки}"; shift 2
AIDER_VERSION="${AIDER_VERSION:-0.86.2}"; PYTEST_VERSION="${PYTEST_VERSION:-9.1.1}"; RUFF_VERSION="${RUFF_VERSION:-0.12.12}"
[ -z "${LITELLM_MASTER_KEY:-}" ] && [ -s "$T/litellm.key" ] && LITELLM_MASTER_KEY="$(cat "$T/litellm.key")"
export OPENAI_API_KEY="${LITELLM_MASTER_KEY:?нет ключа прокси: сначала start_proxy.sh}"   # ключ прокси, не ключ провайдера
export OPENAI_API_BASE=http://127.0.0.1:4000/v1
mkdir -p /tmp/aider
python3 -m venv "$T/va"
"$T/va/bin/pip" install --quiet --disable-pip-version-check "aider-chat==${AIDER_VERSION}" "pytest==${PYTEST_VERSION}" "ruff==${RUFF_VERSION}"
[ -n "${EXTRA_REQ:-}" ] && [ -f "$EXTRA_REQ" ] && "$T/va/bin/pip" install --quiet --disable-pip-version-check -r "$EXTRA_REQ"
export PATH="$T/va/bin:$PATH"       # aider, ruff и python для test-cmd - из этого venv
export AIDER_TEST_CMD="python -m pytest -x -q ${test_args}"
rc=0
aider --config "$here/aider/aider.conf.yml"   --yes-always --no-show-release-notes --no-auto-commits --auto-test   --message-file "$task" "$@" || rc=$?
rm -rf .aider.tags.cache* 2>/dev/null; git diff --check            # пробелы и маркеры слияния в дифф не пускаем
# следы Aider в дереве (в status строка вида "?? .aider..." - перед именем пробел или слэш)
if git status --porcelain | grep -E '(^|[ /])\.aider'; then echo "::error::Aider оставил свои файлы в дереве"; exit 1; fi
exit "$rc"
