"""
Enabling the colors of the log in `config.json` is a write of the app, not a change on disk by someone else: what
`tests/gui/main_window_test.py` (`TestEnableLogColors`) checked and `logs_test.py` (`TestEnableColors`) doesn't.
"""

from openhasp_config_manager.gui.quick.devices.logs import BOTH
from tests.gui.helpers import wait_until
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import TEST_DEVICE


def test_the_config_json_written_with_the_colors_is_no_change_on_disk(app, monkeypatch):
    from openhasp_config_manager.gui.qtcore.log_stream import LogStreamController

    # GIVEN: the colors off in the config.json of the open device
    tab = open_device(app, TEST_DEVICE)
    calls = []

    class Client:
        async def set_ansi_colors(self, enabled):
            calls.append(enabled)

    monkeypatch.setattr(LogStreamController, "_restart", lambda self: None)
    app.logs.log_of(TEST_DEVICE).stream._client_factory = lambda device: Client()
    path = tab.device.path / "config.json"
    path.write_text(path.read_text().replace('"ansi": 1', '"ansi": 0'))
    changes = []
    app.config.changedOnDisk.connect(changes.append)
    app.asker.answers = [BOTH]

    # WHEN
    app.logs.enableColors()

    # THEN: written, and the app knows it wrote it
    wait_until(lambda: calls == [True])
    assert '"ansi": 1' in path.read_text()
    assert app.config.own_writes.foreign({path.resolve()}) == set()

    # WHEN: the watcher reports the write
    app.config._on_changed({path.resolve()})

    # THEN
    assert changes == []
