"""`Dialogs`: a question waits in a nested event loop for what QML answers."""

from PyQt6.QtCore import QTimer

from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, OK, SAVE, SAVE_DISCARD_CANCEL, YES_CANCEL, Dialogs


def _later(action) -> None:
    """Runs `action` once the dialog waits (in its nested event loop)."""
    QTimer.singleShot(0, action)


def test_a_question_waits_for_the_button_pressed(qapp):
    dialogs = Dialogs()
    seen = []

    def press():
        seen.append(dict(dialogs.dialog))
        dialogs.answer(SAVE)

    _later(press)

    # WHEN
    answer = dialogs.ask("Unsaved", "Save it?", SAVE_DISCARD_CANCEL, detail="a.jsonl")

    # THEN
    assert answer == SAVE
    [shown] = seen
    assert (shown["open"], shown["title"], shown["text"], shown["detail"]) == (True, "Unsaved", "Save it?", "a.jsonl")
    assert [button["id"] for button in shown["buttons"]] == ["save", "discard", "cancel"]
    assert dialogs.isOpen is False and dialogs.waiting == 0


def test_esc_answers_with_the_rejecting_button(qapp):
    dialogs = Dialogs()
    _later(dialogs.reject)

    assert dialogs.ask("Remove", "Remove p1b1?", YES_CANCEL) == CANCEL


def test_text_choice_and_check_box_return_what_was_entered(qapp):
    dialogs = Dialogs()

    def enter(action):
        def run():
            action()
            dialogs.answer(OK)

        _later(run)

    enter(lambda: dialogs.setValue("page 2"))
    assert dialogs.ask_text("New file", "Name", default="page") == "page 2"

    enter(lambda: dialogs.setCurrent(1))
    assert dialogs.choose("Instance", "Which one", ["a", "b"]) == "b"

    enter(lambda: dialogs.setChecked(True))
    assert dialogs.ask_checked("Deploy", "Deploy?", YES_CANCEL, check="Purge") == (OK, True)

    _later(dialogs.reject)
    assert dialogs.ask_text("New file", "Name") is None


def test_a_question_while_one_waits_answers_the_first_one_with_its_esc(qapp):
    dialogs = Dialogs()
    answers = []

    def second():
        _later(lambda: dialogs.answer(SAVE))
        answers.append(dialogs.ask("Second", "", SAVE_DISCARD_CANCEL))

    _later(second)

    # WHEN
    answers.append(dialogs.ask("First", "", YES_CANCEL))

    # THEN
    assert answers == [SAVE, CANCEL]
    assert dialogs.waiting == 0


def test_a_question_whose_loop_ends_without_an_answer_gets_its_esc(qapp):
    # quitting ends every event loop (`QCoreApplication.exit`), also the one a question waits in
    dialogs = Dialogs()

    def quit_loop():
        loop, _ = dialogs._waiting
        loop.exit()

    _later(quit_loop)

    # WHEN
    answer = dialogs.ask("Unsaved", "Save it?", SAVE_DISCARD_CANCEL)

    # THEN
    assert answer == CANCEL
    assert dialogs.isOpen is False and dialogs.waiting == 0
