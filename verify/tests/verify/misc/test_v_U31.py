"""V U31 (строка бэклога 1671, этап «Г механизмы»): холодный старт — первая проба после простоя ready 15 с, звук через 10,3 с;
повторная — ready 1,8 с, звук 4,0 с. Приёмка: «run chk_0911_4e4e5ad vs chk2_0911_4e4e5ad» — сравнение двух трасс: первая проба
после простоя против повторной. Трасса первой несёт стадию открытия ``helper`` (хост сам запустил helper — оплаченные 5–11 с
offer_ms холодного старта), трасса повторной — ``spare`` (взяли уже запущенный spare, старт не оплачен, 1,2 с). Это различие
трасс и даёт разбор причины медленного ``upstream_open`` первой сессии.

Код умеет писать стадии каждого открытия в трассу звонка (``controlled_host.open_subscription``: метки helper/spare, offer,
instructions, exchange, connected, started; ``helper_pool.RENEW_AT=0.5`` — простаивающий spare обновляется сам). Не закрыто
приёмкой: живым прогоном хоста тёплая (вторая) трасса должна записать ``spare``, а не ``helper``. Сейчас тёплый open через
настоящий ``serve`` не оставляет в трассе ``spare`` (взятый spare не попадает в записанную строку стадий), поэтому сравнение
«chk» против «chk2» не выносит вердикт — приёмка не выполнена.

Гонит НАСТОЯЩИЙ ControlledMedia host (``helpers_s6_fault.HostRig``: настоящий ``controlled_host.serve``, ``open_subscription``,
``helper_pool.SpareHelper``, трасса звонка ``logs/echo_calls/*.jsonl``): две пробы как два прогона трасс — холодная с пустым
пулом spare («после простоя», старт helper-а оплачен) и тёплая повторная, которой пул обязан отдать уже запущенный spare.
Как на стенде, обе пробы делят один ключ пула (один настоящий helper_path — ``api.__file__`` подменён на общий путь), а трасса
каждой пробы пишется в собственный журнал ``logs/echo_calls`` (как отдельные прогоны chk и chk2). Числа времени — собственные
для прогона, НЕ замер ноутбука/телефона. Красный — на assert поведения из приёмки (метка стадии открытия в трассе тёплой
пробы), не на импорте/фикстуре; заглушек пропуска нет.
"""
import json
import logging

import helpers_s6_fault as F
from echo_sync import controlled_host, helper_pool

COMMON_HELPER = '/tmp/u31_shared_helper_path/watch_audio_helper.py'

class _FakeBridgeOwner:
    def __init__(self):
        self.bridges = []
        self.start_fault = None
        self.setup_script = set()


def _stages_of(home):
    rows = []
    for f in sorted((home / 'logs' / 'echo_calls').glob('*.jsonl')):
        for line in f.read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return [r for r in rows if r.get('ev') == 'open_stages']


def test_chk_vs_chk2_cold_trace_helper_warm_trace_spare(tmp_path, monkeypatch, caplog):
    """Приёмка: трасса chk_0911_4e4e5ad (холодная, после простоя) — стадия ``helper``; трасса chk2_0911_4e4e5ad (тёплая
    повторная) — стадия ``spare``. Обе пробы делят один пул spare (один helper_path, как на стенде); холодная проба идёт с
    пустым пулом, тёплая обязана взять запущенный spare, который конец холодной пробы оставил в пуле. Красный, пока тёплый
    open не запишет ``spare`` (а не ``helper``) в собственную трассу звонка."""
    caplog.set_level(logging.INFO)
    controlled_host._SPARES.clear()
    F.patch_clock(monkeypatch)

    def rig_home(path):
        return F.run(lambda: _run_rig(path, monkeypatch))

    async def _run_rig(path, mp):
        async with F.HostRig(path, mp) as host:
            # как на стенде: helper_path фиксирован для всех прогонов, поэтому пул spare общий между chk и chk2;
            # home при этом свой у каждой пробы — трассы не смешиваются (отдельные журналы).
            host.api.__file__ = COMMON_HELPER
            await host.handshake()
        return host.home

    cold_home = rig_home(tmp_path / 'chk')
    cold_rows = _stages_of(cold_home)
    print('COLD rows n', len(cold_rows))
    for i, r in enumerate(cold_rows):
        print('   COLDROW', i, {k: r.get(k) for k in ('ev', 'helper', 'spare', 'offer', 'started')})
    spare_key = (COMMON_HELPER, 'python')
    print('SPARES after cold:', {str(k): v.bridge is not None for k, v in controlled_host._SPARES.items()})

    warm_home = rig_home(tmp_path / 'chk2')
    warm_rows = _stages_of(warm_home)
    print('WARM rows n', len(warm_rows))
    for i, r in enumerate(warm_rows):
        print('   WARMROW', i, {k: r.get(k) for k in ('ev', 'helper', 'spare', 'offer', 'started')})
    print('SPARES after warm:', {str(k): v.bridge is not None for k, v in controlled_host._SPARES.items()})

    assert cold_rows, 'трасса холодной пробы (chk_0911_4e4e5ad) обязана содержать строку open_stages'
    assert warm_rows, 'трасса тёплой пробы (chk2_0911_4e4e5ad) обязана содержать строку open_stages'
    cold = cold_rows[-1]
    warm = warm_rows[-1]
    cold_keys = set(cold.keys())
    warm_keys = set(warm.keys())
    assert {'offer', 'exchange', 'started'} <= cold_keys, \
        f'холодная трасса обязана назвать стадии открытия (offer/exchange/started): {sorted(cold_keys)}'
    assert {'offer', 'exchange', 'started'} <= warm_keys, \
        f'тёплая трасса обязана назвать стадии открытия (offer/exchange/started): {sorted(warm_keys)}'

    cold_label = 'helper' if 'helper' in cold_keys else ('spare' if 'spare' in cold_keys else None)
    warm_label = 'spare' if 'spare' in warm_keys else ('helper' if 'helper' in warm_keys else None)
    assert cold_label == 'helper' and 'spare' not in cold_keys, \
        f'холодный open (первая проба после простоя) обязан записать стадию "helper" (хост сам запустил helper, старт оплачен), а не "spare": {sorted(cold_keys)}'
    assert warm_label == 'spare' and 'helper' not in warm_keys, \
        f'тёплый повторный open обязан записать стадию "spare" (взяли запущенный spare, старт не оплачен), а не "helper": {sorted(warm_keys)}'
    assert cold_label != warm_label, \
        f'сравнение трасс chk vs chk2 обязано различать стадии открытия: холодный {sorted(cold_keys)} против тёплого {sorted(warm_keys)}'
