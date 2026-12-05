"""Helpers of the tests of the shared backends."""


def page_object(editor, obj_id: int, page: int = 9):
    return next(obj for obj in editor.page_objects if obj.get("page") == page and obj.get("id") == obj_id)


def component_key(editor, file_name: str) -> str:
    return next(component.key for component in editor.session.components if component.path.name == file_name)


def selected_ids(editor):
    return [obj.get("id") for obj in editor.selected]
