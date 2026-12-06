"""
What the Files view shows, without Qt (`gui/domain/files_view.py`): the rows of the tree, what they say, their context
menu and the legend. Ported from the tests of the widget `FileTreeWidget` (`tests/gui/file_tree_test.py`).
"""

from pathlib import Path

from openhasp_config_manager.gui.domain.file_operations import FilePlan
from openhasp_config_manager.gui.domain.file_tree import scan_file_tree
from openhasp_config_manager.gui.domain.files_view import (
    ACCENT,
    EDIT_PART,
    MUTED,
    TARGET,
    TARGET_ICON,
    TEXT,
    FileTree,
    blocked_reason,
    legend_rows,
)

FILES = [
    "common/header.jsonl",
    "common/dialog/offline.jsonl",
    "devices/plate/0_home/content.jsonl",
    "devices/plate/boot.cmd",
    "devices/plate/old.cmd",
    "devices/plate/old.jsonl",
    "devices/plate/vars.yaml",
    "common/parts/card.jsonl",
    "common/parts/label.jsonl",
    "common/parts/old.jsonl",
]


def _tree(tmp_path: Path, variables=("title",), show_all=False) -> FileTree:
    for path in FILES:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("")
    device = tmp_path / "devices" / "plate"
    tree = FileTree(show_all=show_all)
    tree.set_files(
        scan_file_tree(device),
        components={tmp_path / "common/header.jsonl": "header", device / "0_home/content.jsonl": "content"},
        used={
            device / "boot.cmd": "boot.cmd",
            tmp_path / "common/header.jsonl": "boot.cmd",
            device / "0_home/content.jsonl": "boot.cmd",
            tmp_path / "common/dialog/offline.jsonl": "offline.cmd",
            tmp_path / "common/parts/card.jsonl": "boot.cmd",
            tmp_path / "common/parts/label.jsonl": "boot.cmd",
        },
        used_variables={device / "vars.yaml": list(variables)},
        # content includes the card, which includes the label; nothing the plate runs includes old
        includers={
            tmp_path / "common/parts/card.jsonl": [device / "0_home/content.jsonl"],
            tmp_path / "common/parts/label.jsonl": [tmp_path / "common/parts/card.jsonl"],
            tmp_path / "common/parts/old.jsonl": [device / "old.jsonl"],
        },
        common_path=tmp_path / "common",
    )
    tree.set_state({"header": {0}, "content": {1, 2, 3}}, page=1, target="content")
    return tree


def _rows(tree: FileTree) -> dict:
    """:return: the rows that show, by their path relative to the config directory"""
    root = tree.common_path.parent
    return {Path(key).relative_to(root).as_posix() if key != str(root) else ".": values for key, values in tree.rows()}


def _shown_names(tree: FileTree, folder: str) -> list:
    root = tree.common_path.parent
    return [values["name"] for key, values in tree.rows() if Path(key).parent == root / folder]


class TestRows:
    def test_files_show_their_pages_and_the_target(self, tmp_path):
        rows = _rows(_tree(tmp_path))

        content = rows["devices/plate/0_home/content.jsonl"]
        assert content["second"] == "p1–p3"
        assert content["bold"] is True
        assert content["icon"] == TARGET_ICON
        assert "New objects on page 1 are added to this file." in content["tip"]
        header = rows["common/header.jsonl"]
        assert header["bold"] is False
        # objects on page 0 are on every page
        assert header["tone"] == ACCENT
        assert "Shared: saving it changes the pages of every device that loads it." in header["tip"]
        assert rows["common"]["second"] == "shared"
        assert rows["common/dialog/offline.jsonl"]["second"] == "offline.cmd"
        assert rows["common/dialog/offline.jsonl"]["tone"] == MUTED

    def test_a_file_without_objects_on_the_page_is_not_in_the_accent(self, tmp_path):
        tree = _tree(tmp_path)
        tree.set_state({"header": {2}, "content": {1}}, page=1, target="header")

        rows = _rows(tree)

        assert rows["common/header.jsonl"]["tone"] == TEXT
        assert rows["common/header.jsonl"]["bold"] is True
        assert rows["devices/plate/0_home/content.jsonl"]["tone"] == ACCENT

    def test_parts_the_preview_shows_are_used_and_not_dimmed(self, tmp_path):
        tree = _tree(tmp_path)
        rows = _rows(tree)

        # also a part that is only included by another part
        for name in ["card.jsonl", "label.jsonl"]:
            part = rows[f"common/parts/{name}"]
            assert part["second"] == "part"
            assert part["tone"] == TEXT
            assert "The preview shows its objects" in part["tip"]
        assert "devices/plate/0_home/content.jsonl" in rows["common/parts/card.jsonl"]["tip"]
        assert _shown_names(tree, "common/parts") == ["card.jsonl", "label.jsonl"]

    def test_a_part_that_only_unused_files_include_is_not_used(self, tmp_path):
        rows = _rows(_tree(tmp_path, show_all=True))

        assert rows["common/parts/old.jsonl"]["second"] == "not used"
        assert rows["common/parts/old.jsonl"]["italic"] is True

    def test_files_the_plate_never_uses_are_hidden_unless_all_are_shown(self, tmp_path):
        tree = _tree(tmp_path)

        assert _shown_names(tree, "devices/plate") == ["0_home", "boot.cmd", "vars.yaml"]

        tree.show_all = True

        assert _shown_names(tree, "devices/plate") == ["0_home", "boot.cmd", "old.cmd", "old.jsonl", "vars.yaml"]
        assert _rows(tree)["devices/plate/old.cmd"]["second"] == "not used"

    def test_a_used_variable_file_shows_what_is_used_and_is_not_dimmed(self, tmp_path):
        used = _rows(_tree(tmp_path))["devices/plate/vars.yaml"]

        assert used["second"] == "title"
        assert "Used: title" in used["tip"]
        assert used["tone"] == TEXT

    def test_a_folder_without_used_files_is_hidden(self, tmp_path):
        (tmp_path / "devices/plate/unused").mkdir(parents=True)
        (tmp_path / "devices/plate/unused/a.jsonl").write_text("")

        assert "unused" not in _shown_names(_tree(tmp_path), "devices/plate")

    def test_the_config_of_the_device_is_always_shown_as_its_settings(self, tmp_path):
        (tmp_path / "devices/plate").mkdir(parents=True)
        (tmp_path / "devices/plate/config.json").write_text("{}")

        tree = _tree(tmp_path)

        assert _shown_names(tree, "devices/plate") == ["0_home", "boot.cmd", "config.json", "vars.yaml"]
        config = _rows(tree)["devices/plate/config.json"]
        assert config["second"] == "settings"
        assert "settings of the plate" in config["tip"]

    def test_every_top_level_folder_says_what_it_is_for(self, tmp_path):
        for path in ["theme.yaml", "common/header.jsonl", "devices/plate/boot.cmd", "devices/plate/home/page.jsonl"]:
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text("")
        device = tmp_path / "devices" / "plate"
        tree = FileTree(show_all=True)

        tree.set_files(scan_file_tree(device), {}, {}, {}, {}, common_path=tmp_path / "common")

        rows = tree.rows()
        roots = [values for _key, values in rows if values["depth"] == 0]
        assert [(root["name"], root["second"]) for root in roots] == [
            ("Global variables", "global"),
            ("common", "shared"),
            ("plate", "this device"),
        ]
        assert all(str(path) in root["tip"] for root, path in zip(roots, [tmp_path, tmp_path / "common", device]))
        # the icons tell them apart, subfolders have no role
        assert len({root["icon"] for root in roots}) == 3
        assert dict(rows)[str(device / "home")]["second"] == ""


class TestExpanding:
    def test_a_collapsed_folder_hides_its_rows_and_stays_collapsed_when_shown_again(self, tmp_path):
        tree = _tree(tmp_path)
        parts = str(tmp_path / "common/parts")

        assert tree.set_expanded(parts, False)

        assert _shown_names(tree, "common/parts") == []
        assert dict(tree.rows())[parts]["expanded"] is False
        # the files of the device are shown again, e.g. after it was loaded again
        tree.set_files(scan_file_tree(tmp_path / "devices/plate"), {}, {}, {}, {}, common_path=tmp_path / "common")
        tree.show_all = True
        assert _shown_names(tree, "common/parts") == []
        assert not tree.set_expanded(str(tmp_path / "common/header.jsonl"), False), "a file doesn't collapse"

    def test_revealing_a_file_opens_the_folders_around_it(self, tmp_path):
        tree = _tree(tmp_path)
        tree.set_expanded(str(tmp_path / "devices/plate"), False)
        tree.set_expanded(str(tmp_path / "devices/plate/0_home"), False)

        key = tree.key_of_component("content")
        tree.reveal(key)

        assert key in dict(tree.rows())
        assert tree.key_of_component("nothing") is None

    def test_type_ahead_finds_the_next_row_by_its_name(self, tmp_path):
        tree = _tree(tmp_path)
        keys = [key for key, _ in tree.rows()]
        names = {key: values["name"] for key, values in tree.rows()}

        # the search starts at the row it is given: the first row is "common"
        assert names[tree.search("c", keys[0], keys)] == "common"
        found = tree.search("c", keys[1], keys)
        assert names[found] == "card.jsonl"
        assert names[tree.search("c", keys[keys.index(found) + 1], keys)] == "content.jsonl"
        assert names[tree.search("CO", keys[0], keys)] == "common"
        assert tree.search("zzz", keys[0], keys) is None


class TestMenu:
    def _actions(self, tree, path):
        return [entry.action for entry in tree.menu(str(path))]

    def test_a_jsonl_file_that_is_no_page_file_can_be_edited_as_a_part(self, tmp_path):
        tree = _tree(tmp_path, show_all=True)

        # also a part that no page includes (it is shown on its own), not a page file or another file
        assert EDIT_PART in self._actions(tree, tmp_path / "common/parts/label.jsonl")
        assert EDIT_PART in self._actions(tree, tmp_path / "common/parts/old.jsonl")
        for path in ["devices/plate/0_home/content.jsonl", "devices/plate/boot.cmd", "devices/plate/vars.yaml"]:
            assert EDIT_PART not in self._actions(tree, tmp_path / path)

    def test_a_file_of_the_draft_can_be_the_target(self, tmp_path):
        tree = _tree(tmp_path)

        [content] = [e for e in tree.menu(str(tmp_path / "devices/plate/0_home/content.jsonl")) if e.action == TARGET]
        [header] = [e for e in tree.menu(str(tmp_path / "common/header.jsonl")) if e.action == TARGET]

        assert (content.checked, header.checked) == (True, False)
        assert TARGET not in self._actions(tree, tmp_path / "devices/plate/boot.cmd")
        assert content.values()["checkable"] is True

    def test_a_folder_has_new_file_and_folder_but_nothing_to_open(self, tmp_path):
        tree = _tree(tmp_path)

        actions = self._actions(tree, tmp_path / "devices/plate/0_home")

        assert actions[:2] == ["new_file", "new_folder"]
        assert "open" not in actions
        assert actions[-2:] == ["copy_path", "reveal"]


class TestLegend:
    def test_the_legend_explains_the_colors_and_the_second_column(self):
        rows = legend_rows()

        assert "objects on the page shown in the preview" in rows[0]["text"]
        assert rows[0]["tone"] == ACCENT
        assert any(row["italic"] and row["second"] == "not used" for row in rows)
        # every key a row of the tree has
        assert set(rows[0]) - {"text"} == set(_tree_row_keys())


def _tree_row_keys():
    from openhasp_config_manager.gui.domain.files_view import row_values

    return row_values("", "").keys()


class TestBlocked:
    def test_unsaved_changes_in_the_files_a_plan_changes_block_it(self, tmp_path):
        plan = FilePlan("Rename a", moves=[(tmp_path / "a", tmp_path / "b")])

        assert blocked_reason(plan, [tmp_path / "a" / "x.jsonl"], []).startswith("The draft has unsaved changes")
        assert blocked_reason(plan, [], [tmp_path / "b"]) == "The text editor has unsaved changes in b. Save them first."
        assert blocked_reason(plan, [tmp_path / "c.jsonl"], [tmp_path / "c.jsonl"]) is None
