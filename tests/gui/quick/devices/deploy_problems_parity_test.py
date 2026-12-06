"""
The problems of a failed deployment in the Devices view: what each one says. Ported from `TestDialog` of
`tests/gui/deploy_problems_test.py` (the dialog of the widget window); opening its location is checked in
`devices_test.py` and `flows/save_revert_deploy_test.py`.
"""

from openhasp_config_manager.check import Issue
from openhasp_config_manager.gui.domain.problems import Severity
from tests.helpers import TEST_DEVICE

ISSUE = Issue(
    Severity.ERROR,
    "Unknown variable 'pages' in the variable 'page_index'",
    device=TEST_DEVICE,
    file="common/room/vars.yaml",
    line=2,
    hints=("No YAML file defines 'pages'.",),
)


def test_shows_the_error_where_it_is_and_how_to_fix_it(ui):
    # GIVEN
    window = ui()
    app = window.app

    # WHEN
    app.draftActions.show_deploy_problems(TEST_DEVICE, [ISSUE])

    # THEN: as written, not escaped
    window.wait_until(lambda: window.shows("deployProblems"))
    assert window.text("deployProblemsTitle") == f"Can't deploy {TEST_DEVICE}"
    assert window.text("deployProblem_0") == "Unknown variable 'pages' in the variable 'page_index'"
    assert window.text("deployProblemLocation_0") == "common/room/vars.yaml:2"
    assert [hint.property("text") for hint in window.items("deployProblemHint")] == ["• No YAML file defines 'pages'."]
