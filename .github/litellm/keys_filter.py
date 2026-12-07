# Убирает из конфига LiteLLM развёртывания, у которых ключ задан как os.environ/ИМЯ, а переменная пустая или не задана.
# Новый ключ GigaChat = только секрет GIGACHAT_API_KEY_<N> в окружении agents: строка развёртывания уже в config.yaml,
# без секрета её здесь нет (иначе прокси слал бы запросы с пустым ключом и ловил 401). Вызов: python keys_filter.py config.yaml
import os
import sys

import yaml

path = sys.argv[1]
conf = yaml.safe_load(open(path, encoding="utf8"))


def has_key(dep):
    key = str((dep.get("litellm_params") or {}).get("api_key", ""))
    return not key.startswith("os.environ/") or bool(os.environ.get(key.split("/", 1)[1], "").strip())


kept = [d for d in conf["model_list"] if has_key(d)]
groups = {}
for d in kept:
    groups[d["model_name"]] = groups.get(d["model_name"], 0) + 1
print("litellm-keys: развёртываний %d из %d; по группам %s" % (len(kept), len(conf["model_list"]), groups))
conf["model_list"] = kept
yaml.safe_dump(conf, open(path, "w", encoding="utf8"), allow_unicode=True, sort_keys=False)
