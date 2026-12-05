"""
The files of an `EditorState`: where new objects go, what the Files tree and the Page JSONL see, without a window. Ported
from `tests/gui/page_layout_editor/files_test.py`.
"""

from openhasp_config_manager.gui.domain.draft.page_objects import OpenHASPWidgetType
from openhasp_config_manager.gui.quick.window.dialogs import YES
from tests import TestBase
from tests.gui.quick.shared.helpers import component_key, page_object


class TestFiles(TestBase):
    def test_new_objects_go_to_the_chosen_file_in_edit_mode(self, editor):
        # GIVEN
        home = component_key(editor, "page.jsonl")
        editor.set_target_component(home)

        # WHEN
        editor.objects.add(OpenHASPWidgetType.LABEL)

        # THEN
        added = editor.working_objects[home][-1]
        assert (added["page"], added["obj"]) == (9, "label")
        assert editor.target_component == home
        assert editor.edit_mode is True
        assert editor.selected == [added]

    def test_a_new_tab_goes_into_the_tabview_of_the_page(self, editor):
        # GIVEN
        home = component_key(editor, "page.jsonl")
        editor.set_target_component(home)
        editor.objects.add(OpenHASPWidgetType.TABVIEW)
        tabview = editor.working_objects[home][-1]

        # WHEN
        editor.objects.add(OpenHASPWidgetType.TAB)

        # THEN
        assert editor.working_objects[home][-1]["parentid"] == tabview["id"]

    def test_a_tab_needs_a_tabview_on_the_page(self, editor):
        # GIVEN
        home = component_key(editor, "page.jsonl")
        editor.set_target_component(home)
        count = len(editor.working_objects[home])

        # WHEN
        editor.objects.add(OpenHASPWidgetType.TAB)

        # THEN
        assert len(editor.working_objects[home]) == count

    def test_the_problems_never_name_removed_objects(self, editor, dialogs):
        # GIVEN: objects with problems (outside of the screen), and a listener that looks them up like the code part does
        editor.set_edit_mode(True)
        for obj in list(editor.page_objects):
            editor.session.set_source_value(obj, "x", 1000)
        assert editor.problems
        looked_up = []
        editor.stateChanged.connect(lambda: looked_up.extend(editor.session.line_of(p.obj) for p in editor.problems))
        editor.select([obj for obj in editor.page_objects if obj.get("page") == 9])
        dialogs.answer = YES

        # WHEN
        editor.objects.remove_selected()

        # THEN
        assert [obj for obj in editor.page_objects if obj.get("page") == 9] == []
        assert editor.problems == []
        assert editor.selected == []

    def test_the_chosen_file_is_remembered_for_the_next_start(self, make_editor, tmp_path):
        from PyQt6.QtCore import QSettings

        from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore

        # GIVEN
        def start():
            return make_editor(ui_session=UiSessionStore(tmp_path / "cfg", QSettings()))

        first = start()
        home = component_key(first, "page.jsonl")

        # WHEN
        first.set_target_component(home)

        # THEN
        assert start().target_component == home

    def test_without_a_choice_new_objects_go_to_the_file_of_the_page(self, editor):
        assert editor.target_component == component_key(editor, "editor.jsonl")

    def test_file_state_has_the_pages_of_each_file(self, editor):
        # WHEN
        pages, page, target = editor.file_state()

        # THEN
        assert pages[component_key(editor, "editor.jsonl")] == {1, 9}
        assert page == 9
        assert target == component_key(editor, "editor.jsonl")

    def test_highlighting_a_file_dims_the_objects_of_the_other_files(self, editor):
        # GIVEN
        editor.set_page(1)

        # WHEN
        editor.highlight_component(component_key(editor, "editor.jsonl"))

        # THEN
        dimmed = {obj["id"]: editor.is_dimmed(obj) for obj in editor.page_objects}
        assert (dimmed[50], dimmed[1]) == (False, True)

    def test_selecting_an_object_of_another_file_ends_the_highlight(self, editor):
        # GIVEN
        editor.set_page(1)
        editor.set_edit_mode(True)
        editor.highlight_component(component_key(editor, "editor.jsonl"))
        revealed = []
        editor.selectedComponentChanged.connect(revealed.append)

        # WHEN
        editor.select([page_object(editor, 1, page=1)])

        # THEN
        assert revealed == [component_key(editor, "page.jsonl")]
        assert not any(editor.is_dimmed(obj) for obj in editor.page_objects)


class TestHighlightComponent(TestBase):
    def _dimmed_ids(self, editor):
        return {obj["id"] for obj in editor.page_objects if editor.is_jsonl_dimmed(obj)}

    def test_the_jsonl_dims_the_objects_of_other_files(self, editor):
        # GIVEN: the objects of page 9 are all in editor.jsonl
        ids = {obj["id"] for obj in editor.page_objects}

        # WHEN
        editor.highlight_component(component_key(editor, "page.jsonl"))
        other_file = self._dimmed_ids(editor)
        editor.highlight_component(component_key(editor, "editor.jsonl"))
        same_file = self._dimmed_ids(editor)
        editor.highlight_component(None)

        # THEN
        assert other_file == ids
        assert same_file == set()
        assert self._dimmed_ids(editor) == set()

    def test_selecting_an_object_dims_the_lines_of_other_files_but_not_the_preview(self, editor):
        # GIVEN: an object of another file on page 9
        editor.set_edit_mode(True)
        other = editor.session.add_object(
            component_key(editor, "page.jsonl"), {"page": 9, "id": 60, "obj": "label", "text": "other", "x": 0, "y": 0}
        )
        own = page_object(editor, 1)

        # WHEN
        editor.select([own])
        dimmed_while_selected = self._dimmed_ids(editor)
        dimmed_in_preview = [obj["id"] for obj in editor.page_objects if editor.is_dimmed(obj)]
        editor.select([other])
        dimmed_for_other = self._dimmed_ids(editor)
        editor.select([])

        # THEN
        assert dimmed_while_selected == {60}
        assert dimmed_in_preview == []
        assert dimmed_for_other == {obj["id"] for obj in editor.page_objects} - {60}
        assert self._dimmed_ids(editor) == set()
