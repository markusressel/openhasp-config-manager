import pytest

from tests import TestBase
from tests.gui.helpers import wait_until

pytest.importorskip("PyQt6")


from openhasp_config_manager.gui.domain.log_history import LogLinkState  # noqa: E402
from openhasp_config_manager.gui.qtcore.log_stream import LogStreamController  # noqa: E402
from openhasp_config_manager.openhasp_client.logs import LogConnectionEvent, parse_log_line  # noqa: E402

ERROR = "[   1.000][1/2  3][4/5  6] FILE: Failed to open"
PLAIN = "[   2.000][1/2  3][4/5  6] HASP: Hello"


class _FakeClient:
    """Follows a log that sends the given items, then waits (a connection that stays open)."""

    created = []

    def __init__(self, device, items=()):
        self.device = device
        self.items = items
        self.started = False
        self.cancelled = False
        _FakeClient.created.append(self)

    async def follow_logs(self, reconnect=True):
        import asyncio

        assert reconnect
        self.started = True
        try:
            for item in self.items:
                yield item
            await asyncio.sleep(3600)
        except asyncio.CancelledError:
            self.cancelled = True
            raise


class _Device:
    def __init__(self, name):
        self.name = name


class TestLogStreamController(TestBase):
    @pytest.fixture(autouse=True)
    def _stop_streams(self, async_loop):
        self._controllers = []
        yield
        for controller in self._controllers:
            controller.stop()
        wait_until(lambda: all(client.cancelled or not client.started for client in _FakeClient.created))

    def _controller(self, async_loop, items=()):
        _FakeClient.created = []
        controller = LogStreamController(client_factory=lambda device: _FakeClient(device, items))
        self._controllers.append(controller)
        entries, states, changed = [], [], []
        controller.entriesReceived.connect(entries.extend)
        controller.stateChanged.connect(lambda state, error: states.append((state, error)))
        controller.deviceChanged.connect(lambda: changed.append(True))
        return controller, entries, states, changed

    def test_there_is_no_connection_while_nobody_looks(self, async_loop):
        # GIVEN
        controller, entries, states, _ = self._controller(async_loop)

        # WHEN
        controller.set_device(_Device("plate"))

        # THEN
        assert controller.state == LogLinkState.INACTIVE
        assert _FakeClient.created == []

    def test_streams_while_active_and_stops_when_hidden(self, async_loop):
        # GIVEN
        controller, entries, states, _ = self._controller(
            async_loop, [LogConnectionEvent(True), parse_log_line(PLAIN), LogConnectionEvent(False, "reset")]
        )
        controller.set_device(_Device("plate"))

        # WHEN
        controller.set_active(True)

        # THEN
        wait_until(lambda: controller.state == LogLinkState.RECONNECTING)
        assert [entry.text for entry in entries] == [PLAIN]
        assert [state for state, _ in states] == [
            LogLinkState.INACTIVE,
            LogLinkState.CONNECTING,
            LogLinkState.CONNECTED,
            LogLinkState.RECONNECTING,
        ]
        assert states[-1][1] == "reset"

        # WHEN
        controller.set_active(False)

        # THEN
        assert controller.state == LogLinkState.INACTIVE
        wait_until(lambda: _FakeClient.created[0].cancelled)

    def test_another_device_starts_a_new_stream(self, async_loop):
        # GIVEN
        controller, entries, states, changed = self._controller(async_loop)
        controller.set_active(True)
        controller.set_device(_Device("one"))
        wait_until(lambda: _FakeClient.created and _FakeClient.created[0].started)

        # WHEN
        controller.set_device(_Device("two"))

        # THEN
        wait_until(lambda: len(_FakeClient.created) == 2)
        assert [client.device.name for client in _FakeClient.created] == ["one", "two"]
        wait_until(lambda: _FakeClient.created[0].cancelled)
        assert len(changed) == 2

    def test_the_same_device_again_keeps_the_stream(self, async_loop):
        # GIVEN
        controller, _, _, changed = self._controller(async_loop)
        controller.set_active(True)
        controller.set_device(_Device("plate"))
        wait_until(lambda: len(_FakeClient.created) == 1)

        # WHEN: the devices were reloaded
        controller.set_device(_Device("plate"))

        # THEN
        assert len(_FakeClient.created) == 1
        assert len(changed) == 1

    def test_tells_when_the_plate_sends_no_colors(self, async_loop):
        # GIVEN
        lines = [parse_log_line(f"[{i:4}.000][1/2  3][4/5  6] HASP: a") for i in range(10)]
        controller, entries, states, _ = self._controller(async_loop, lines)
        missing = []
        controller.colorsMissingChanged.connect(missing.append)
        controller.set_device(_Device("plate"))

        # WHEN
        controller.set_active(True)

        # THEN
        wait_until(lambda: controller.colors_missing)
        assert missing == [True]

        # WHEN: the stream starts over, with a plate that sends colors
        controller.set_active(False)

        # THEN
        assert missing == [True, False]

    def test_colors_are_not_missing_when_lines_have_them(self, async_loop):
        # GIVEN
        colored = "\x1b[97m[   1.000][1/2  3][4/5  6]\x1b[97m HASP: a"
        controller, entries, *_ = self._controller(async_loop, [parse_log_line(colored) for _ in range(15)])
        controller.set_device(_Device("plate"))

        # WHEN
        controller.set_active(True)

        # THEN
        wait_until(lambda: len(entries) == 15)
        assert not controller.colors_missing

    def test_no_device(self, async_loop):
        # GIVEN
        controller, *_ = self._controller(async_loop)
        controller.set_active(True)
        controller.set_device(_Device("plate"))
        wait_until(lambda: _FakeClient.created and _FakeClient.created[0].started)

        # WHEN
        controller.set_device(None)

        # THEN
        assert controller.state == LogLinkState.NO_DEVICE
        wait_until(lambda: _FakeClient.created[0].cancelled)
