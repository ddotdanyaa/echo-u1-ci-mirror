"""V6 U109 (P0): сторож связи с «мёртвой рукой» (единый контроллер VPN).

Приёмка: после смерти выхода система сама включает следующий и подтверждает это по факту связи; отдельный проверяющий («мёртвая рука»)
делает следующий шаг, если основной сторож завис или не справился; стенд без сети: сценарий «отказ 13.11 11:13» кончается автоматическим
восстановлением связи за срок из проекта; выход сменён и подтверждён пробами.

Тест гонит НАСТОЯЩИЙ host (controlled_host.serve) через HostRig (виртуальное время, фейковые телефон, помощник, SAPI, поиск).
Сценарий: звонок открыт (local_fallback=on), облако умирает посреди звонка → звонок не закрывается, слышна одна строка «Облако недоступно»,
мёртвая рука (_local_retries) через LOCAL_RETRY_FIRST_S возвращает облако, слышна «Связь с облаком вернулась.», и следующий вопрос
снова отвечает облако (выход сменён и подтверждён пробами).

Красный на текущем коде: мёртвая рука восстанавливает канал и говорит «Связь с облаком вернулась.», но следующий вопрос не
проходит через восстановленный канал — человек слышит «Нет ответа. Повторите вопрос.» вместо ответа облака. Проба (контрольный
вопрос) не подтверждает смену выхода.
"""
import json

from helpers_spoken_diagnostics import run_host, responses
from echo_sync.native_media_socket import LOCAL_RETRY_FIRST_S

LOCAL_OPENED = 'Облако недоступно. Отвечаю из местных баз.'
LOCAL_BACK = 'Связь с облаком вернулась.'
Q = 'Сколько будет тридцать шесть плюс девять?'
A = 'Сорок пять.'


def _write_profile(tmp_path):
    (tmp_path / 'home' / 'materials').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'home' / 'materials' / 'echo_settings.json').write_text(
        json.dumps({'local_ear': 'act', 'fast_text': 'on', 'text_transport': 'http', 'reserve_text': 'on',
                    'tail_guard': 'on', 'ear_release': 'on', 'instant': 'on', 'local_fallback': 'on',
                    'two_witnesses': 'on', 'stop_in_flight': 'on', 'refuse_anchor': 'job',
                    'repeat_seconds': 2.0, 'max_auto_repeats': 3}), encoding='utf-8')


def test_the_dead_hand_restores_the_cloud_and_the_probe_confirms_the_new_output(tmp_path, monkeypatch):
    """After the cloud dies mid-call the call must survive, the listener hears the local line once, the dead hand
    (_local_retries) restores the cloud within the project's LOCAL_RETRY_FIRST_S and says «Связь с облаком вернулась.»,
    and the next question — the probe that confirms the output change — is answered by the restored cloud."""
    _write_profile(tmp_path)

    async def body(host):
        await host.advance(1)
        # the cloud channel dies mid-call: the bridge's reader meets EOF
        host.bridge.inbox.put_nowait(None)
        await host.advance(2)
        assert not host.finished, 'the call must survive the cloud death'
        said = [r['text'] for r in responses(host.ws.frames)]
        assert LOCAL_OPENED in said, 'the listener must hear why the cloud is gone: %s' % said
        # the dead hand: _local_retries tries the cloud again after LOCAL_RETRY_FIRST_S
        await host.advance(LOCAL_RETRY_FIRST_S + 1)
        said2 = [r['text'] for r in responses(host.ws.frames)]
        assert LOCAL_BACK in said2, 'the dead hand must restore the cloud and say so: %s' % said2
        # the probe: the next question must be answered by the restored cloud (the output was changed and confirmed by a probe)
        await host.ask(Q)
        await host.answer(A)
        await host.advance(6)
        spoken = [r['text'] for r in responses(host.ws.frames)]
        assert A in spoken, 'the restored cloud must answer the next question (the probe confirms the output change): %s' % spoken
    run_host(tmp_path, monkeypatch, body, lookup=['ok'], synth=['ok'])
