"""
How a row of the Files tree (`FileRow`) shares its width between the name and the second column. Ported from
`TestFileTreeWidget.test_a_long_second_column_does_not_shorten_the_names` of `tests/gui/file_tree_test.py`.
"""

import json

from openhasp_config_manager.gui.domain.files_view import row_values

# a variable file that uses many variables: a long second column
ROW = row_values("vars.yaml", "code-json", second=", ".join(f"a_rather_long_variable_name_{i}" for i in range(10)))

SOURCE = f"""
import QtQuick
import Ohcm.Files

Window {{
    width: 400
    height: 60
    FileRow {{
        objectName: "row"
        width: parent.width
        row: {json.dumps(ROW)}
    }}
}}
"""


def _texts(ui) -> dict:
    """:return: the texts of the row (name, second column) by what they say"""
    return {item.property("text"): item for item in ui.all_items() if item.inherits("QQuickText")}


def test_a_long_second_column_does_not_shorten_the_names(make_qml):
    # GIVEN: room for the name
    ui = make_qml(SOURCE)
    row = ui.item("row")
    texts = _texts(ui)
    name, second = texts[ROW["name"]], texts[ROW["second"]]
    available = row.property("available")
    assert row.property("nameNeeds") + 80 < available

    # THEN: the name is shown in full, the second column gets the rest (shortened), and nothing is wider than the row
    assert not name.property("truncated")
    assert name.width() >= row.property("nameNeeds")
    assert 0 < second.width() and second.property("truncated")
    assert name.width() + row.property("gap") + second.width() <= available

    # WHEN: the row gets too narrow for the name
    ui.window.setWidth(90)
    ui.settle()
    available = row.property("available")
    assert available - row.property("gap") - available // 3 < row.property("nameNeeds")

    # THEN: the name is shortened, the second column keeps a third
    assert second.width() == available // 3
    assert name.property("truncated")
    assert name.width() + row.property("gap") + second.width() <= available
