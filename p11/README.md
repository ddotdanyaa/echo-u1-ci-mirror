# П11: заготовки дня 2 (Д2.1, Д2.3, №30)

Файлы: `workflows/verdict-trunk.yml` (в дерево `claude/one`), `litellm/config.yaml`, `aider/aider.conf.yml`, `scripts/{start_proxy,run_aider}.sh`, `tests/check.py`.
Приёмка локально: `<python с PyYAML> -X utf8 tests/check.py` -> `OK` (разбор YAML, контракт имён, ключи только `os.environ/`, цепочки запасных без циклов, `bash -n`). Живое — только день 2.
Ничего не опубликовано; зеркало, Actions, Trunk не тронуты.

## Порядок включения на дне 2 (после С5: день 1 принял первую правку, поезд идёт)
1. Закрепить SHA ворот: заменить нули в `GATES_SHA` на SHA ветки `factory-gates` (тот же, что в `train.yml`).
2. LiteLLM + ключи (шаг 3 ниже) проверять ДО Trunk: он ничего не ломает у поезда.
3. Проба ключей, ветка `station-next`, вход `target=toy/one` (решение 6): одно задание Actions, окружение `agents`:
   `start_proxy.sh` (задать `LITELLM_VERSION`, версию закрепить uv lock) -> по одному запросу в группы `giga`, `gemma`, `gemini-flash-lite`, `openrouter-free`, `cohere`.
   Проверяет: имена моделей провайдеров (в конфиге они по документации), что `ssl_verify` берёт путь из `os.environ/`, что GigaChat AI Studio (Bearer) проходит с машины GitHub, что 429 на одном ключе уводит вызов на соседний/запасной (остывание), что `drop_params` гасит `reasoning_effort`. Поиск ключей в журнале задания = 0 (критерий Д2.3).
4. Aider на игрушечном проекте: `run_aider.sh <задача.txt> <тест> <файлы>` на `toy/one`, карточка с красным тестом. Проверяет: три флага + `--auto-test` реально прогоняют тест и дают зелёный; `git status` после — без `.aider*` и без правки `.gitignore`; `git diff --check` чист. Версию Aider закрепить (`AIDER_VERSION`).
5. `verdict-trunk.yml`: коммитом в `toy/one`, затем в `claude/one` (ворота `keep()` режут `.github/` у кандидатов, поэтому только координатор). Первая проба — живой PR игрушечной ветки через очередь: ветка `trunk-merge/*` породила один запуск; задание называется `verdict` и в Trunk виден как Required Status; код 0 на заведомо зелёном, 1 на кандидате с новым красным; хэш дерева итога равен проверенному. Если `trunk-merge/*` не запускает файл, проба Д2.1 переходит к встроенной очереди GitHub.

## Вопросы к контракту (решает координатор)
1. Снято: `s0.yml` сверен с pkg/p4_train (вход только `sha`, выходы `collected`, `shards`, артефакты `shard-<n>`); подготовка junit и N = max(кандидат, база) как в train.yml; база берётся с головы `factory-gates`.
2. GigaChat: AI Studio (Bearer, без OAuth), снято 05.12: GIGACHAT_API_KEY - ключ AI Studio.
4. Код 3 в `verdict` (нет базы/осколков) сам не перезапускается: ждёт сторожа П9 (`rerun_failed`). Убедиться, что он следит и за `verdict-trunk`.

## 05.12 (вторая проба): GigaChat через AI Studio без OAuth (`giga_token.sh` удалён), имена Google и OpenRouter взяты из списков раннера (`probe/discover.sh`); лестница GigaChat-4-708B -> gemma-4-31b-it -> gemini-3.5-flash-lite -> nemotron-3-ultra :free -> cohere. Строка про 404 выше устарела.
