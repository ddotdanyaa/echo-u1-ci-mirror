"""V R31-3 (backlog row 1626): the cheap Stop-hook without a model — the capture must be cleared when the turn ends.

Row: «Stop-хук: дёшево, без модели; свидетельство привязано к SHA; защита от рекурсии; аварийный выход, ошибка хука не блокирует навсегда».
Приёмка: «хук срабатывает на тестовой сессии» — when a test turn runs through the plugin's llm_execution middleware,
the stop hook must fire: the capture state for that turn is cleared after the turn completes, so a replay of the same
turn_id finds no leftover text (recursion protection). On the current code the capture is stored but never cleared —
a stale capture would be re-fed on replay (recursion risk). A red test is a defect card for the plugin's execute path
(missing clear of the capture after the turn).
"""
import sys
from pathlib import Path
from types import SimpleNamespace as S

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


@pytest.fixture
def plugin_ctx(tmp_path, monkeypatch):
    """A minimal fake Hermes context that records registered hooks/middleware."""
    hooks = {}
    middleware = {}
    fake_home = tmp_path
    hermes_mod = S(get_hermes_home=lambda: fake_home)
    monkeypatch.setitem(sys.modules, 'hermes_constants', hermes_mod)
    ctx = S(
        get_config=lambda key, default=None: None,
        register_hook=hooks.__setitem__,
        register_middleware=middleware.__setitem__,
        register_cli_command=lambda *a, **k: None,
    )
    return ctx, hooks, middleware


def test_stop_hook_clears_capture_after_turn(plugin_ctx):
    """Acceptance: «хук срабатывает на тестовой сессии» — after a turn completes via llm_execution,
    the capture state must be cleared (recursion protection). A replay of the same turn_id must find
    no leftover text, otherwise a stale capture would be re-fed (recursion)."""
    ctx, hooks, middleware = plugin_ctx
    import echo_sync
    echo_sync.register(ctx)
    CODEX = dict(provider='openai-codex', api_mode='codex_responses',
                 base_url='https://chatgpt.com/backend-api/codex', model='gpt-4')
    # capture the input for the turn
    hooks['pre_llm_call'](user_message='First question', session_id='s1', turn_id='t1', **CODEX)
    # run the turn through the middleware (the stop of the turn)
    middleware['llm_execution'](request={}, next_call=lambda req: 1/0, session_id='s1', turn_id='t1', **CODEX)
    # The stop hook must have cleared the capture. The plugin instance is the bound object
    # whose _texts holds the state; recover it via the middleware closure.
    plugin = middleware['llm_execution'].__self__
    assert ('s1', 't1') not in plugin._texts, (
        f'stop hook must clear the capture after the turn; leftover keys: {list(plugin._texts)}'
    )
