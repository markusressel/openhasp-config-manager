from pathlib import Path


from openhasp_config_manager.gui.domain.file_tree import (
    FileKind,
    default_target_component,
    format_pages,
    relative_config_path,
    scan_file_tree,
)
from openhasp_config_manager.gui.domain.draft.model import ComponentSource
from tests import TestBase


def _component(key: str, is_common: bool = False) -> ComponentSource:
    return ComponentSource(key=key, path=Path(key), content="", is_common=is_common, sources=[])


def _names(node):
    return node.name if not node.children else (node.name, [_names(child) for child in node.children])


class TestScanFileTree(TestBase):
    def test_common_and_device_folders_with_their_relevant_files(self, tmp_path):
        # GIVEN
        for path in [
            "common/dialog/offline.jsonl",
            "common/page_header.jsonl",
            "common/image.png",
            "common/config.json",
            "devices/plate/0_home/0_header.jsonl",
            "devices/plate/0_home/config.json",
            "devices/plate/0_home/page.cmd",
            "devices/plate/images/logo.png",
            "devices/plate/boot.cmd",
            "devices/plate/config.json",
            "devices/plate/vars.yaml",
            "devices/plate/.hidden.jsonl",
            "devices/other/other.jsonl",
        ]:
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text("")

        # WHEN
        roots = scan_file_tree(tmp_path / "devices" / "plate")

        # THEN
        assert [_names(root) for root in roots] == [
            ("common", [("dialog", ["offline.jsonl"]), "page_header.jsonl"]),
            ("plate", [("0_home", ["0_header.jsonl", "page.cmd"]), "boot.cmd", "config.json", "vars.yaml"]),
        ]
        home = roots[1].children[0]
        assert home.kind == FileKind.FOLDER
        assert [child.kind for child in home.children] == [FileKind.JSONL, FileKind.CMD]
        # only the config.json of the device folder holds the settings of the plate
        assert [child.kind for child in roots[1].children[2:]] == [FileKind.CONFIG, FileKind.VARIABLES]

    def test_global_variable_files_of_the_config_directory(self, tmp_path):
        # GIVEN
        for path in ["theme.yaml", "global.vars.yaml", ".hidden.yaml", "README.md", "devices/plate/boot.cmd"]:
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text("")

        # WHEN
        roots = scan_file_tree(tmp_path / "devices" / "plate")

        # THEN: only the files of the config directory itself, not its folders
        assert [_names(root) for root in roots] == [
            (tmp_path.name, ["global.vars.yaml", "theme.yaml"]),
            ("plate", ["boot.cmd"]),
        ]
        assert [child.kind for child in roots[0].children] == [FileKind.VARIABLES, FileKind.VARIABLES]

    def test_without_common_folder(self, tmp_path):
        # GIVEN
        (tmp_path / "devices" / "plate").mkdir(parents=True)
        (tmp_path / "devices" / "plate" / "boot.cmd").write_text("")

        # WHEN
        roots = scan_file_tree(tmp_path / "devices" / "plate")

        # THEN
        assert [root.name for root in roots] == ["plate"]


class TestFormatPages(TestBase):
    def test_ranges(self):
        assert format_pages([4, 0, 2, 3, 3]) == "p0, p2–p4"
        assert format_pages([1]) == "p1"
        assert format_pages([]) == ""


class TestRelativeConfigPath(TestBase):
    def test_relative_to_the_config_directory(self, tmp_path):
        device = tmp_path / "devices" / "plate"

        assert relative_config_path(device / "0_home" / "a.jsonl", device) == "devices/plate/0_home/a.jsonl"
        assert relative_config_path(tmp_path / "common" / "b.jsonl", device) == "common/b.jsonl"


class TestDefaultTargetComponent(TestBase):
    def test_device_file_with_most_objects_on_the_page_even_if_a_shared_one_has_more(self):
        components = [_component("header", is_common=True), _component("a"), _component("b")]
        objects = {
            "header": [{"page": 1}, {"page": 1}, {"page": 1}],
            "a": [{"page": 2}],
            "b": [{"page": 1}],
        }

        assert default_target_component(components, objects, page=1) == "b"

    def test_last_device_file_if_none_has_objects_on_the_page(self):
        components = [_component("a"), _component("b"), _component("header", is_common=True)]

        assert default_target_component(components, {"header": [{"page": 3}]}, page=3) == "b"

    def test_shared_file_only_without_device_files(self):
        components = [_component("x", is_common=True), _component("y", is_common=True)]

        assert default_target_component(components, {"x": [{"page": 1}]}, page=1) == "x"
        assert default_target_component(components, {}, page=1) == "y"

    def test_no_components(self):
        assert default_target_component([], {}, page=1) is None

    def test_the_later_file_on_a_tie(self):
        components = [_component("0_header"), _component("1_content")]
        objects = {"0_header": [{"page": 1}], "1_content": [{"page": 1}]}

        assert default_target_component(components, objects, page=1) == "1_content"


class TestUsedFiles(TestBase):
    def test_files_run_by_the_startup_scripts(self):
        # GIVEN
        from openhasp_config_manager.gui.domain.file_tree import used_files
        from openhasp_config_manager.openhasp_client.model.component import CmdComponent, JsonlComponent

        def cmd(name, *commands):
            return CmdComponent(name=name, type="cmd", path=Path(name), content="", commands=list(commands))

        def jsonl(name):
            return JsonlComponent(name=name, type="jsonl", path=Path(name), content="")

        cmds = [
            cmd("boot.cmd", "run L:/a.jsonl", "run L:/page.cmd"),
            cmd("page.cmd", "run L:/b.jsonl", "run L:/boot.cmd"),
            cmd("online.cmd", "run /a.jsonl", "run /c.jsonl"),
            cmd("unused.cmd", "run L:/d.jsonl"),
        ]
        jsonls = [jsonl(name) for name in ["a.jsonl", "b.jsonl", "c.jsonl", "d.jsonl"]]

        # WHEN
        result = used_files(cmds, jsonls, Path("."))

        # THEN
        assert {str(path): script for path, script in result.items()} == {
            "boot.cmd": "boot.cmd",
            "a.jsonl": "boot.cmd",
            "page.cmd": "boot.cmd",
            "b.jsonl": "boot.cmd",
            "online.cmd": "online.cmd",
            "c.jsonl": "online.cmd",
        }

    def test_files_included_by_the_files_that_are_run(self, tmp_path):
        # GIVEN: a part includes another one, and a file with invalid JSON is run
        from openhasp_config_manager.gui.domain.file_tree import used_files
        from openhasp_config_manager.openhasp_client.model.component import CmdComponent, JsonlComponent

        def jsonl(name, content=""):
            return JsonlComponent(name=name, type="jsonl", path=tmp_path / name, content=content)

        boot = CmdComponent(
            name="boot.cmd", type="cmd", path=tmp_path / "boot.cmd", content="", commands=["run L:/a.jsonl", "run L:/b.jsonl"]
        )
        jsonls = [
            jsonl("a.jsonl", '{"page": 1, "id": 1}\n{"!include": "parts/p.jsonl"}\n{"!include": "parts/nope.jsonl"}'),
            jsonl("b.jsonl", '{"page": 1, "id": }'),
            jsonl("parts/p.jsonl", '{"!include": "parts/q.jsonl"}\n{"!include": "a.jsonl"}'),
            jsonl("parts/q.jsonl"),
            jsonl("parts/unused.jsonl"),
        ]

        # WHEN
        result = used_files([boot], jsonls, tmp_path)

        # THEN
        assert sorted(path.relative_to(tmp_path).as_posix() for path in result) == [
            "a.jsonl",
            "b.jsonl",
            "boot.cmd",
            "parts/p.jsonl",
            "parts/q.jsonl",
        ]
        assert set(result.values()) == {"boot.cmd"}

    def test_the_files_that_include_a_part(self, tmp_path):
        # GIVEN: two files include the same part, one of them twice
        from openhasp_config_manager.gui.domain.file_tree import including_files
        from openhasp_config_manager.openhasp_client.model.component import JsonlComponent

        def jsonl(name, content=""):
            return JsonlComponent(name=name, type="jsonl", path=tmp_path / name, content=content)

        jsonls = [
            jsonl("a.jsonl", '{"!include": "parts/p.jsonl"}\n{"!include": "parts/p.jsonl"}\n{"!include": "nope.jsonl"}'),
            jsonl("b.jsonl", '{"!include": "parts/p.jsonl"}'),
            jsonl("parts/p.jsonl", '{"!include": "parts/q.jsonl"}'),
            jsonl("parts/q.jsonl"),
        ]

        # WHEN
        result = including_files(jsonls, tmp_path)

        # THEN
        assert {
            part.relative_to(tmp_path).as_posix(): [path.relative_to(tmp_path).as_posix() for path in paths]
            for part, paths in result.items()
        } == {"parts/p.jsonl": ["a.jsonl", "b.jsonl"], "parts/q.jsonl": ["parts/p.jsonl"]}
