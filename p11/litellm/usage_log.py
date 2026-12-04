"""Журнал вызовов LiteLLM для пробы стыка: одна строка JSON на попытку (успех/отказ). Без тел запросов и ключей."""
import json, os, re
from litellm.integrations.custom_logger import CustomLogger

_OUT = os.environ.get("USAGE_LOG", "/tmp/usage.jsonl")
_KEY = re.compile(r"(sk-|AIza|Bearer |Basic |sk-or-v1-)[A-Za-z0-9_=+/.\-]{6,}")


def _w(rec):
    try:
        with open(_OUT, "a", encoding="utf8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _rec(kind, kwargs, start, end):
    lp = kwargs.get("litellm_params") or {}
    md = lp.get("metadata") or {}
    r = {"event": kind, "model": kwargs.get("model"), "group": md.get("model_group"),
         "secs": round((end - start).total_seconds(), 2), "t_end": round(end.timestamp(), 2)}
    return r


class UsageLog(CustomLogger):
    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        try:
            r = _rec("ok", kwargs, start_time, end_time)
            r["answered_model"] = getattr(response_obj, "model", None)
            u = getattr(response_obj, "usage", None)
            if u is not None:
                r["tokens"] = [getattr(u, "prompt_tokens", None), getattr(u, "completion_tokens", None)]
            _w(r)
        except Exception:
            pass

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        try:
            r = _rec("fail", kwargs, start_time, end_time)
            e = kwargs.get("exception")
            r["code"] = getattr(e, "status_code", None)
            r["error"] = _KEY.sub(r"\1***", str(e))[:600]
            _w(r)
        except Exception:
            pass


proxy_handler_instance = UsageLog()
