"""
Deploy and "Deploy and remove other files" are disabled while the editor is busy, by themselves: the commands follow
`busyChanged` of the editor of the active tab (`Shell`, `EDITOR_SIGNALS`). The port of
`tests/gui/deploy_purge_test.py::TestDeployActions::test_are_disabled_while_the_editor_is_busy`;
`draft_actions_test.py::TestDeploy::test_are_disabled_while_the_editor_is_busy` asks the commands again itself.
"""

import pytest

from tests.gui.quick.shared.helpers import open_device
from tests.helpers import TEST_DEVICE, copy_test_config, write_page


@pytest.fixture
def app(make_app, tmp_path):
    root = copy_test_config(tmp_path)
    write_page(root, '{"page": 1, "id": 1, "obj": "label", "text": "A"}\n')
    app = make_app(root)
    open_device(app, TEST_DEVICE)
    return app


def test_deploy_is_disabled_while_the_editor_is_busy(app):
    enabled = app.commands.enabledMap
    assert enabled["deploy"] and enabled["deploy_purge"]
    busy = app.tabs.editor.busy

    # WHEN
    busy.enter()

    # THEN
    enabled = app.commands.enabledMap
    assert not enabled["deploy"] and not enabled["deploy_purge"]

    # WHEN
    busy.leave()

    # THEN
    enabled = app.commands.enabledMap
    assert enabled["deploy"] and enabled["deploy_purge"]
