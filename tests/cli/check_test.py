import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from openhasp_config_manager.check import check_config
from openhasp_config_manager.cli import cli
from openhasp_config_manager.gui.domain.problems import Severity
from tests.helpers import DEVICE_DIR, copy_test_config, create_config_manager, write_page

@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return copy_test_config(tmp_path)


def _check(cfg_root: Path, device=None, hints=False):
    """:param hints: whether to keep the hints (the test config has variables nothing uses)"""
    devices, issues = check_config(create_config_manager(cfg_root), device)
    return devices, [issue for issue in issues if hints or issue.severity != Severity.HINT]


class TestCheck:
    def test_a_clean_config_has_no_issues(self, cfg_root):
        # WHEN
        devices, issues = _check(cfg_root)

        # THEN
        assert devices == ["test_device"]
        assert issues == []

    def test_nothing_is_written_to_the_output_directory(self, cfg_root):
        # WHEN
        _check(cfg_root)

        # THEN
        assert not (cfg_root.parent / "output").exists()

    def test_problems_of_the_pages_have_file_and_line(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label"}\n{"page": 9, "id": 2, "obj": "btn", "x": 470, "y": 0}\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        [issue] = issues
        assert issue.severity == Severity.WARNING
        assert issue.message == "p9b2 is outside of the screen: right by 70 px"
        assert (issue.device, issue.file, issue.line, issue.object) == ("test_device", f"{DEVICE_DIR}/editor.jsonl", 2, "p9b2")

    def test_a_name_that_two_files_of_a_folder_define_is_a_warning(self, cfg_root):
        # GIVEN
        (cfg_root / "a.yaml").write_text("colors:\n  text: red\n")
        (cfg_root / "b.yaml").write_text("other: 1\ncolors:\n  text: blue\n")

        # WHEN
        _, issues = _check(cfg_root)

        # THEN: the one that wins
        [issue] = issues
        assert issue.severity == Severity.WARNING
        assert issue.message == (
            "'colors.text' is also defined in a.yaml of the same folder: b.yaml wins, because its name comes later"
        )
        assert (issue.file, issue.line) == ("b.yaml", 3)

    def test_two_files_with_the_same_name_on_the_plate_are_an_error(self, cfg_root):
        # GIVEN
        (cfg_root / DEVICE_DIR / "a_b").mkdir()
        (cfg_root / DEVICE_DIR / "a_b" / "c.jsonl").write_text('{"page": 9, "id": 1, "obj": "label"}\n')
        (cfg_root / DEVICE_DIR / "a").mkdir()
        (cfg_root / DEVICE_DIR / "a" / "b_c.jsonl").write_text('{"page": 9, "id": 2, "obj": "label"}\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        [issue] = issues
        assert issue.severity == Severity.ERROR
        assert "devices/test_device/a/b_c.jsonl and devices/test_device/a_b/c.jsonl" in issue.message
        assert "'a_b_c.jsonl'" in issue.message

    def test_an_unknown_name_in_x_is_one_error(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "btn", "x": "{{ nope }}"}\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN: the validation of a deployment fails on it too, but it is reported once, at its line
        errors = [issue for issue in issues if issue.severity == Severity.ERROR]
        assert [(issue.message, issue.line) for issue in errors] == [("p9b1: x is not a number: {{ nope }}", 1)]

    def test_a_percentage_in_the_theme_is_no_error(self, cfg_root):
        # GIVEN
        (cfg_root / "theme.yaml").write_text('theme:\n  obj:\n    btn:\n      w: "50%"\n')
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "btn"}\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert issues == []

    def test_a_masked_password_is_an_error(self, cfg_root):
        # GIVEN: the passwords as openHASP writes them into a downloaded config.json
        config_file = cfg_root / DEVICE_DIR / "config.json"
        config = json.loads(config_file.read_text())
        config["mqtt"]["pass"] = "********"
        config["http"]["pass"] = "********"
        config_file.write_text(json.dumps(config))

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert [(issue.severity, issue.file) for issue in issues] == [(Severity.ERROR, f"{DEVICE_DIR}/config.json")] * 2
        assert "'mqtt.pass'" in issues[0].message
        assert "'http.pass'" in issues[1].message
        assert "replace it with the real password" in issues[0].message

    def test_a_missing_key_of_config_json_is_named_with_its_section_and_file(self, cfg_root):
        # GIVEN
        config_file = cfg_root / DEVICE_DIR / "config.json"
        config = json.loads(config_file.read_text())
        del config["gui"]["bcklinv"]
        config_file.write_text(json.dumps(config))

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        [issue] = issues
        assert issue.severity == Severity.ERROR
        assert issue.message.endswith(f"{DEVICE_DIR}/config.json: the key 'gui.bcklinv' is missing")

    def test_unknown_template_variables_are_warnings(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label", "text": "{{ no_such_variable }}"}\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        [issue] = issues
        assert issue.severity == Severity.WARNING
        assert issue.message == "p9b1: text: Unknown variable: 'no_such_variable' is undefined"
        assert issue.line == 1

    def test_texts_that_look_like_placeholders_but_are_not_replaced_are_warnings(self, cfg_root):
        # GIVEN
        write_page(
            cfg_root,
            '{"page": 9, "id": 1, "obj": "label", "text": "%ip%"}\n'
            '{"page": 9, "id": 2, "obj": "label", "text": "IP: %ip%"}\n',
        )

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        [issue] = issues
        assert issue.severity == Severity.WARNING
        assert issue.message.startswith("p9b2: text: openHASP replaces %ip% only when it is the whole text")
        assert issue.line == 2

    def test_nested_templates_are_not_unknown_variables(self, cfg_root):
        # GIVEN
        write_page(
            cfg_root,
            '{"page": 9, "id": 1, "obj": "label", "x": 5}\n'
            '{"page": 9, "id": 2, "obj": "label", "x": "{{ (p{{ 9 }}b1.x | int) + 5 }}"}\n',
        )

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert issues == []

    def test_what_a_deployment_fails_on_is_an_error_with_the_file(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label"}\n{"page": 9, "id": 1, "obj": "btn"}\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        errors = [issue for issue in issues if issue.severity == Severity.ERROR]
        assert any(issue.message.startswith("Validation failed: Duplicate id") and issue.file for issue in errors)
        assert any(issue.message == "p9b1: the id is used by 2 objects" and issue.line == 1 for issue in errors)
        assert issues[0].severity == Severity.ERROR

    def test_a_file_that_can_not_be_parsed_is_an_error_and_the_rest_is_still_checked(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label", "x": 470}\n{"page": 9, "id": }\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert any(issue.severity == Severity.ERROR and issue.file == f"{DEVICE_DIR}/editor.jsonl" for issue in issues)

    def test_an_unclosed_object_is_an_error(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label"}\n{"page": 9, "id": 2,\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert any(issue.severity == Severity.ERROR and "not closed" in issue.message for issue in issues)

    def test_this_and_the_objects_of_the_page_are_no_unknown_variables(self, cfg_root):
        # GIVEN
        write_page(
            cfg_root,
            '{"page": 9, "id": 1, "obj": "label", "w": "{{ this.h }}", "h": 9, "x": "{{ b2.x }}"}\n{"page": 9, "id": 2, "x": 1}\n',
        )

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert issues == []

    def test_variables_that_depend_on_each_other_in_a_cycle_are_an_error(self, cfg_root):
        # GIVEN
        (cfg_root / "computed.vars.yaml").write_text('a: "{{ b }}"\nb: "{{ a + 1 }}"\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert issues and all(issue.severity == Severity.ERROR for issue in issues)
        assert any("The variables depend on each other in a cycle: a -> b -> a" in issue.message for issue in issues)

    def test_an_unknown_device_is_an_error(self, cfg_root):
        # WHEN
        devices, issues = _check(cfg_root, "nope")

        # THEN
        assert devices == []
        assert [issue.message for issue in issues] == ["No device matches the filter: nope"]


class TestIncludes:
    def _processing_errors(self, cfg_root):
        _, issues = _check(cfg_root)
        return [issue for issue in issues if issue.message.startswith("Can't process the file: ")]

    def test_an_error_of_a_directive_has_the_file_and_line_of_the_directive_and_the_chain(self, cfg_root):
        # GIVEN: the part includes a file that doesn't exist
        (cfg_root / "common" / "parts").mkdir()
        (cfg_root / "common" / "parts" / "row.jsonl").write_text(
            '{"page": 9, "id": "{{ id }}"}\n{"!include": "common/parts/nope.jsonl"}\n'
        )
        write_page(cfg_root, '{"page": 9, "id": 1}\n{"!include": "common/parts/row.jsonl", "for": {"id": [5]}}\n')

        # WHEN
        [issue] = self._processing_errors(cfg_root)

        # THEN
        assert issue.severity == Severity.ERROR
        assert issue.message == "Can't process the file: The file to include doesn't exist: common/parts/nope.jsonl"
        assert (issue.file, issue.line, issue.included_at) == (
            "common/parts/row.jsonl",
            2,
            (f"{DEVICE_DIR}/editor.jsonl:2 (id=5)",),
        )
        assert str(issue).startswith("common/parts/row.jsonl:2: error: Can't process the file: The file to include")
        assert str(issue).endswith(f"(included at {DEVICE_DIR}/editor.jsonl:2 (id=5)) [test_device]")

    def test_every_error_of_the_directives_is_reported(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"!import": "a.jsonl"}\n{"!include": "a.json"}\n')

        # WHEN
        issues = self._processing_errors(cfg_root)

        # THEN
        assert [(issue.line, issue.included_at) for issue in issues] == [(1, None), (2, None)]

    def test_an_object_of_a_part_that_cant_be_rendered_is_reported_in_the_part(self, cfg_root):
        # GIVEN
        (cfg_root / "common" / "dot.jsonl").write_text('// the dot\n{"page": 9, "id": 2, "x": "{{ \'a\' + 1 }}"}\n')
        write_page(cfg_root, '{"!include": "common/dot.jsonl"}\n')

        # WHEN
        [issue] = self._processing_errors(cfg_root)

        # THEN
        assert issue.message == 'Can\'t process the file: can only concatenate str (not "int") to str'
        assert (issue.file, issue.line, issue.included_at) == ("common/dot.jsonl", 2, (f"{DEVICE_DIR}/editor.jsonl:1",))

    def test_problems_of_included_objects_are_reported_in_the_part(self, cfg_root):
        # GIVEN: the second dot is outside of the screen, and its text uses a variable that doesn't exist
        (cfg_root / "common" / "dot.jsonl").write_text(
            '{"page": 9, "id": "{{ id }}", "obj": "label", "x": "{{ id * 300 }}", "w": 10, "text": "{{ nope }}"}\n'
        )
        write_page(cfg_root, '{"page": 9, "id": 9, "obj": "obj"}\n{"!include": "common/dot.jsonl", "for": {"id": [1, 2]}}\n')

        # WHEN
        _, issues = _check(cfg_root)

        # THEN
        assert [(issue.severity, issue.message, issue.file, issue.line, issue.included_at) for issue in issues] == [
            (
                Severity.WARNING,
                "p9b2 is outside of the screen: right by 130 px",
                "common/dot.jsonl",
                1,
                (f"{DEVICE_DIR}/editor.jsonl:2 (id=2)",),
            ),
            (
                Severity.WARNING,
                "p9b1: text: Unknown variable: 'nope' is undefined",
                "common/dot.jsonl",
                1,
                (f"{DEVICE_DIR}/editor.jsonl:2 (id=1)",),
            ),
            (
                Severity.WARNING,
                "p9b2: text: Unknown variable: 'nope' is undefined",
                "common/dot.jsonl",
                1,
                (f"{DEVICE_DIR}/editor.jsonl:2 (id=2)",),
            ),
        ]

    def test_a_part_alone_is_not_checked(self, cfg_root):
        # GIVEN: the part needs the variables of an instance
        (cfg_root / "common" / "dot.jsonl").write_text('{"page": 9, "id": "{{ id }}", "x": "{{ id * 2 }}"}\n')
        write_page(cfg_root, '{"!include": "common/dot.jsonl", "vars": {"id": 3}}\n')

        # THEN
        assert self._processing_errors(cfg_root) == []


class TestUnusedVariables:
    def _unused_file(self, cfg_root):
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label", "text": "{{ used }}"}\n')
        (cfg_root / DEVICE_DIR / "vars.yaml").write_text("used: 1\nunused: 2\n")

    def test_variables_no_device_uses_are_hints_with_file_and_line(self, cfg_root):
        # GIVEN
        self._unused_file(cfg_root)

        # WHEN
        _, issues = _check(cfg_root, hints=True)

        # THEN
        [issue] = [issue for issue in issues if issue.file.endswith("devices/test_device/vars.yaml") and issue.line == 2]
        assert issue.severity == Severity.HINT
        assert issue.message == "Not used: no file of any device uses unused"
        assert (issue.file, issue.line, issue.device) == (f"{DEVICE_DIR}/vars.yaml", 2, None)

    def test_they_are_not_reported_when_only_one_device_is_checked(self, cfg_root):
        # GIVEN
        self._unused_file(cfg_root)

        # WHEN
        _, issues = _check(cfg_root, "test_device", hints=True)

        # THEN: other devices might use them
        assert issues == []

    def test_hints_are_counted_apart_and_do_not_fail_the_check(self, cfg_root):
        # GIVEN
        self._unused_file(cfg_root)

        # WHEN
        result = CliRunner().invoke(cli, ["check", "-c", str(cfg_root)])

        # THEN
        assert result.exit_code == 0
        assert f"{DEVICE_DIR}/vars.yaml:2: hint: Not used" in result.stdout
        assert "Checked 1 device: 0 errors, 0 warnings, " in result.stdout and " hints" in result.stdout


class TestCheckCommand:
    def test_json_output_is_clean_and_the_exit_code_tells_about_errors(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label"}\n{"page": 9, "id": 1, "obj": "btn"}\n')

        # WHEN
        result = CliRunner().invoke(cli, ["check", "-c", str(cfg_root), "--json"])

        # THEN
        assert result.exit_code == 1
        data = json.loads(result.stdout)
        assert data["ok"] is False
        assert data["devices"] == ["test_device"]
        assert {issue["severity"] for issue in data["issues"]} == {"error", "hint"}

    def test_warnings_do_not_fail(self, cfg_root):
        # GIVEN
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label", "x": 470}\n')

        # WHEN
        result = CliRunner().invoke(cli, ["check", "-c", str(cfg_root)])

        # THEN
        assert result.exit_code == 0
        assert (
            f"{DEVICE_DIR}/editor.jsonl:1: warning: p9b1 is outside of the screen: right by 70 px [test_device]" in result.stdout
        )
        assert "Checked 1 device: 0 errors, 1 warning" in result.stdout
