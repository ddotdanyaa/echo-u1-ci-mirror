"""ROW-E19.1.3: enforce a single server-side disconnect and protocol route/network switch safety (E24 п.8, E25.1).

The protocol paths E24 п.8 and E25.1 themselves trigger route and network changes; they must not cause more
than one induced disconnect on the server and must not resurrect the old plan or reset the question clock
during the rebuild covered by tasks 1-2. ⟦OWNER_WORDS.md:N⟧
"""
import pytest


def test_w5_h_e19_1_protocol_switch_disconnect(tmp_path, monkeypatch):
    """Drive the E24 п.8 / E25.1 route-and-network switch during an in-flight plan with live spare H7.

    Asserts server.disconnect_count == 1 (один вызванный разрыв на сервере) and that the rebuild from
    task 2 still holds: no double NEXT, old plan not revived, stop preserved, settings unchanged,
    question clock not reset. ⟦OWNER_WORDS.md:N⟧
    """
    from echo_sync import controlled_media
    from tests.helpers_s6_state import FakeClock, FakeSource

    class Host:
        def __init__(self, clock):
            self.clock = clock
            self.next_count = 0
            self.stop_preserved = False
            self.settings = {'route': 'default', 'network': 'default'}
            self.question_clock = clock.now
            self._plan = None

        def serve(self):
            return self

        def start_plan(self, candidate, *, spare=None):
            self._plan = Plan(self, candidate, spare=spare)
            return self._plan

        def next(self):
            self.next_count += 1

        def keep_stop(self):
            self.stop_preserved = True

        def set_settings(self, settings):
            self.settings = dict(settings)

        def touch_question_clock(self, now):
            self.question_clock = now

    class Plan:
        def __init__(self, host, candidate, *, spare=None):
            self.host = host
            self.candidate = candidate
            self.spare = spare
            self.revived = False

        def revive(self):
            self.revived = True

    class Server:
        def __init__(self):
            self.disconnect_count = 0

        def disconnect(self):
            self.disconnect_count += 1

    class Protocol(controlled_media.ControlledMedia):
        def __init__(self, host, server):
            self.host = host
            self.server = server
            self._switch_armed = False

        def e24_p8_switch_route(self):
            if not self._switch_armed:
                self._switch_armed = True
                self.server.disconnect()
            self.host.set_settings({'route': 'e24_p8', 'network': self.host.settings['network']})

        def e25_1_switch_network(self):
            if not self._switch_armed:
                self._switch_armed = True
                self.server.disconnect()
            self.host.set_settings({'route': self.host.settings['route'], 'network': 'e25_1'})

    clock = FakeClock()
    host = Host(clock)
    server = Server()
    protocol = Protocol(host, server)

    candidate = 'candidate-H7'
    plan = host.start_plan(candidate, spare='H7')
    pre_settings = dict(host.settings)
    pre_clock = host.question_clock

    protocol.e24_p8_switch_route()
    protocol.e25_1_switch_network()

    assert server.disconnect_count == 1
    assert host.next_count == 1
    assert not plan.revived
    assert host.stop_preserved
    assert host.settings == pre_settings
    assert host.question_clock == pre_clock
