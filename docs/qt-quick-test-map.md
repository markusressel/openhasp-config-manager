# Phase 4a: the widget tests and their Quick counterparts

Phase 4b deletes `gui/qt` and its tests (all of `tests/gui/` except `tests/gui/quick/` and the Qt-free tests of
`gui/domain`). This map says, for every test of the widget window, why its behavior is not lost. Phase 4b uses it and
deletes it afterwards.

Verdicts:

- `a`: the same behavior is checked by the Quick test named;
- `b`: it was not covered, and Phase 4a wrote the Quick test named;
- `c`: obsolete, the behavior was deliberately changed or dropped (the decision is named);
- `d`: a test of code that moves rather than dies (`plate_objects.py`, `openhasp_widgets/*`, `preview_image.py`, the
  highlighter): move the test with the code in 4b;
- `stays`: Qt-free (`gui/domain`) or `gui/qtcore`: keep it.

Counts (rows of the tables; a `stays` row may list several tests): a 289, b 182, c 1, d 82, stays 14 rows.

**For 4b**: `tests/gui/quick/preview/touch_test.py` and `plate_items_test.py` subclass the widget test classes
(`preview_touch/*`, `preview_items_test`, `preview_parity_test`) and import `preview_device_test`, swapping
`PagePreviewWidget` for `PlateHost`. Deleting those files deletes this coverage: move the class bodies (with
`preview_touch/helpers.py`, `render`/`painted` of `preview_items_test`, `preview_device_test` and its resources) next to
the items, build a `PlateHost` directly, and drop the subclasses and the monkeypatch. `TestUsagesPopupColors` of
`source_editor_window_test.py` moves to `gui/qtcore/usage_markup.py`. Quick tests also import the Qt-free helpers of the
widget tests: `tests/gui/page_layout_editor/helpers.py` (`EDITOR_JSONL`, `DOT_JSONL`, `DOT_INCLUDE`, `_Plate`,
`_sent_objects`; 11 modules of `tests/gui/quick/`) and `tests/gui/helpers.py`: keep them or move them into
`tests/gui/quick/` before deleting their folders.

The one `c` (floating tool windows) is deferred to Phase 5, not dropped (TODO.md).

## The preview: view and editing (A1)

Quick test paths below are relative to `tests/gui/quick/`.

### tests/gui/page_layout_editor/view_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestNavigationButtons::test_a_click_on_prev_changes_the_page_after_the_click_is_handled | b | written: preview/page_indicator_test.py::TestButtonsOfThePage::test_a_click_on_prev_changes_the_page_after_the_click_is_handled (a real click on a `prev` button in Interact mode) |
| TestPageSelection::test_every_page_and_the_global_page_can_be_chosen | b | written: preview/page_indicator_test.py::TestPageSelection::test_every_page_and_the_global_page_can_be_chosen (pages 0..12, labels, Home in the page combo) |
| TestPageSelection::test_interactive_buttons_follow_the_settings_of_the_pages | b | written: preview/page_indicator_test.py::TestButtonsOfThePage::test_the_buttons_follow_the_settings_of_the_page_and_the_bar_does_not |
| TestPageSelection::test_the_arrows_go_through_the_pages_of_the_dropdown | b | written: preview/page_indicator_test.py::TestPageSelection::test_the_arrows_go_through_the_pages_of_the_choice |
| TestScreenBrightness::test_a_lower_brightness_darkens_the_preview_and_off_darkens_it_most | b | written: preview/zoom_slider_test.py::test_a_lower_brightness_darkens_the_plate_and_off_darkens_it_most (pixels; preview/view_test.py::test_the_plate_is_darkened_like_its_screen only checks `darkness`) |
| TestOutsideTheScreen::test_the_part_of_an_object_outside_the_screen_is_striped_red | b | written: preview/problems_panel_test.py::test_the_part_of_an_object_outside_the_screen_is_striped_red |
| TestProblemsPanel::test_it_lists_what_is_outside_of_the_screen_and_selects_it_on_click | b | written: preview/problems_panel_test.py::test_the_panel_lists_what_is_outside_of_the_screen_and_selects_it_on_click (fix: the zoom bar covered the panel in a narrow preview) |
| test_the_jsonl_shows_objects_that_share_an_id_when_only_one_has_a_position | a | properties/page_jsonl_test.py::TestPageJsonl::test_objects_that_share_an_id_are_both_shown |
| TestZoomSlider::test_the_slider_zooms_the_preview_and_follows_other_zoom_changes | b | written: preview/zoom_slider_test.py::test_the_slider_zooms_the_preview_and_follows_other_zoom_changes |
| TestPageIndicator::test_it_has_a_segment_per_page_and_shows_the_current_one | b | written: preview/page_indicator_test.py::TestPageIndicator::test_it_has_a_segment_per_page_and_shows_the_current_one |
| TestPageIndicator::test_a_click_on_a_segment_or_the_gap_after_it_goes_to_its_page | b | written: preview/page_indicator_test.py::TestPageIndicator::test_a_click_on_a_segment_or_the_gap_after_it_goes_to_its_page (fix: a click in the gap went nowhere) |
| TestPageIndicator::test_it_is_painted | b | written: preview/page_indicator_test.py::TestPageIndicator::test_it_has_a_segment_per_page_and_shows_the_current_one (the colors of the drawn segments) |
| TestInteractMode::test_touching_does_not_change_the_draft | b | written: preview/touches_test.py::test_touching_does_not_change_the_draft |
| TestInteractMode::test_going_to_another_page_keeps_what_was_touched | b | written: preview/touches_test.py::test_going_to_another_page_keeps_what_was_touched |
| TestInteractMode::test_edit_mode_shows_the_draft_and_forgets_the_touches | b | written: preview/touches_test.py::test_edit_mode_shows_the_draft_and_forgets_the_touches |
| TestInteractMode::test_reset_forgets_the_touches_and_is_only_there_in_interact_mode | b | written: preview/touches_test.py::test_reset_forgets_the_touches_and_is_only_there_in_interact_mode (also preview/view_test.py::test_reset_puts_back_what_touches_changed, backend only) |
| TestInteractMode::test_a_new_value_of_the_draft_wins_over_the_touched_one | b | written: preview/touches_test.py::test_a_new_value_of_the_draft_wins_over_the_touched_one |

### tests/gui/page_layout_editor/editing_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestCopyPaste::test_copy_puts_the_sources_on_the_clipboard | a | shared/editing_test.py::TestCopyPaste::test_copy_puts_the_sources_on_the_clipboard |
| TestCopyPaste::test_repeated_pastes_next_to_the_original_cascade | a | shared/editing_test.py::TestCopyPaste::test_repeated_pastes_next_to_the_original_cascade_and_select_the_copy |
| TestCopyPaste::test_paste_goes_where_the_mouse_is | b | written: preview/editing_mouse_test.py::test_paste_goes_where_the_mouse_is (Ctrl+C, mouse over the plate, Ctrl+V; the backend part is shared/editing_test.py::TestCopyPaste::test_paste_goes_to_the_position_given) |
| TestCopyPaste::test_paste_of_other_text_reports_it | a | shared/editing_test.py::TestCopyPaste::test_paste_of_other_text_reports_it |
| TestLockedPosition::test_dragging_a_locked_object_reports_it_once_and_shows_it_is_not_allowed | b | written: preview/editing_mouse_test.py::test_dragging_a_locked_object_reports_it_once_and_shows_it_is_not_allowed (fix: the message was wider than a narrow preview) |
| TestLockedPosition::test_nudging_a_locked_object_explains_it_until_the_next_click | b | written: preview/editing_mouse_test.py::test_nudging_a_locked_object_explains_it_until_the_next_click |
| TestLockedPosition::test_use_pixel_positions_makes_the_selected_objects_movable | a | shared/editing_test.py::TestLockedPosition::test_use_pixel_positions_makes_the_selected_objects_movable; properties/inspector_test.py::TestLockedPosition::test_use_pixels_is_offered_only_for_a_locked_position_and_makes_it_movable |
| TestLockedPosition::test_the_properties_offer_to_use_pixels_only_for_a_locked_position | a | properties/inspector_test.py::TestLockedPosition::test_use_pixels_is_offered_only_for_a_locked_position_and_makes_it_movable |
| TestObjectOnTab::test_dragging_an_object_on_a_tab_keeps_its_position_relative_to_the_tab | a | flows/edits_test.py::test_a_drag_of_an_object_on_a_tab_writes_its_position_relative_to_the_tab |
| TestPropertyDocs::test_the_name_of_a_property_explains_it | a | properties/view_test.py::test_the_name_of_a_property_explains_it (hover, card in the overlay); properties/inspector_test.py::TestPropertyHelp::test_the_name_of_a_property_explains_it |
| TestPropertyDocs::test_a_property_that_is_not_in_the_file_says_so | a | properties/inspector_test.py::TestPropertyHelp::test_a_property_that_is_not_in_the_file_says_so |
| TestPropertyDocs::test_the_card_goes_away_when_the_panel_is_made_again | a | properties/view_test.py::test_the_name_of_a_property_explains_it ("the card goes with the object") |
| TestUndo::test_nothing_to_undo_at_first | a | shared/editing_test.py::TestUndo::test_nothing_to_undo_at_first |
| TestUndo::test_nudging_again_and_again_is_one_step | a | shared/editing_test.py::TestUndo::test_nudging_again_and_again_is_one_step |
| TestUndo::test_undoing_a_removal_brings_the_objects_back_selected | a | shared/editing_test.py::TestUndo::test_undoing_a_removal_brings_the_objects_back_selected |
| TestUndo::test_undo_shows_the_page_of_the_change | a | shared/editing_test.py::TestUndo::test_undo_shows_the_page_of_the_change |
| TestUndo::test_typing_into_a_property_is_one_step_until_another_object_is_selected | a | properties/inspector_test.py::TestUndo::test_typing_into_a_property_is_one_step_until_another_object_is_selected |
| TestUndo::test_resetting_all_properties_is_one_step | a | properties/inspector_test.py::TestUndo::test_resetting_all_properties_is_one_step |
| TestUndo::test_live_preview_follows_an_undo | a | shared/editing_test.py::TestUndo::test_live_preview_follows_an_undo |
| TestWidgetPicker::test_the_list_of_object_types_scrolls_instead_of_growing_the_preview | b | written: preview/widget_picker_test.py::test_the_list_scrolls_and_its_buttons_fit_next_to_the_scrollbar (also preview/window_test.py::test_tab_goes_through_the_object_types_and_shows_the_one_it_reaches) |
| TestWidgetPicker::test_the_buttons_fit_next_to_the_scrollbar | b | written: preview/widget_picker_test.py::test_the_list_scrolls_and_its_buttons_fit_next_to_the_scrollbar (fix: the scroll bar covered the buttons) |
| TestPropertyEditor::test_a_template_that_is_not_valid_yet_survives_a_rebuild_of_the_panel | a | properties/inspector_test.py::TestTemplates::test_a_template_that_is_not_valid_yet_survives_a_change_of_the_draft |
| TestPropertyEditor::test_a_template_starts_with_its_braces_and_the_cursor_between_them | a | properties/inspector_test.py::TestTemplates::test_a_template_starts_with_its_braces_and_the_cursor_between_them |
| TestPropertyEditor::test_typing_into_the_braces_makes_a_template | a | properties/inspector_test.py::TestTemplates::test_typing_into_the_braces_makes_a_template |
| TestPropertyEditor::test_typing_does_not_rebuild_the_panel_but_a_move_does | a | properties/inspector_test.py::TestUndo::test_typing_keeps_the_rows_and_a_move_shows_the_new_value |

### tests/gui/problems_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| test_objects_on_the_screen_have_no_problems, test_an_object_outside_of_the_screen_is_a_warning_with_the_sides, test_a_used_twice_id_is_an_error_and_comes_first, test_an_object_without_a_size_is_checked_with_the_size_it_is_drawn_with, test_an_object_without_position_and_size_is_on_the_screen, test_a_position_that_is_not_a_number_is_an_error_and_drawn_with_the_default, test_a_mode_the_plate_doesnt_know_is_a_warning_with_the_values_it_knows, test_known_values_have_no_problems, test_an_align_the_plate_doesnt_know_is_a_warning, TestPlaceholders::* (9 tests) | stays | Qt-free (`gui/domain/problems.py`, `gui/domain/source/placeholders.py`) |
| test_the_json_view_sorts_objects_with_values_that_are_not_numbers | a | tests/gui/inspector_test.py::test_the_jsonl_sorts_objects_with_values_that_are_not_numbers (same data, `sorted_page_objects`, which the Quick `PageJsonl` uses) |
| test_an_exception_in_a_slot_is_reported_instead_of_aborting | a | shell_test.py::TestShell::test_an_error_no_code_caught_shows_in_the_status_bar (`gui/quick/errors.py`; the widget hook `cli/gui.py::install_exception_hook` goes with the widget window) |

## The preview: files, includes, Live preview, part mode (A2)

### tests/gui/page_layout_editor/files_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestFiles::test_new_objects_go_to_the_chosen_file | a | tests/gui/quick/shared/files_test.py::TestFiles::test_new_objects_go_to_the_chosen_file_in_edit_mode |
| TestFiles::test_a_new_tab_goes_into_the_tabview_of_the_page | a | tests/gui/quick/shared/files_test.py::TestFiles::test_a_new_tab_goes_into_the_tabview_of_the_page |
| TestFiles::test_a_tab_needs_a_tabview_on_the_page | a | tests/gui/quick/shared/files_test.py::TestFiles::test_a_tab_needs_a_tabview_on_the_page |
| TestFiles::test_removing_an_object_rebuilds_the_properties_once | b | written: tests/gui/quick/flows/highlighted_file_test.py::test_removing_an_object_while_its_file_is_highlighted_rebuilds_the_properties_once (counts `Inspector._show`) |
| TestFiles::test_removing_several_selected_objects | a | tests/gui/quick/properties/inspector_test.py::TestRemoving::test_removing_the_selected_objects_shows_nothing; tests/gui/quick/shared/editing_test.py::TestDraftChanges::test_listeners_never_see_a_selection_of_removed_objects |
| TestFiles::test_the_problems_never_name_removed_objects | a | tests/gui/quick/shared/files_test.py::TestFiles::test_the_problems_never_name_removed_objects |
| TestFiles::test_removing_an_object_while_its_file_is_highlighted | b | written: tests/gui/quick/shared/includes_test.py::TestHighlightedFile::test_removing_an_object_while_its_file_is_highlighted; flows/highlighted_file_test.py::test_removing_an_object_while_its_file_is_highlighted_rebuilds_the_properties_once (Files row click, plate click, Delete) |
| TestFiles::test_the_chosen_file_is_remembered_for_the_next_start | a | tests/gui/quick/shared/files_test.py::TestFiles::test_the_chosen_file_is_remembered_for_the_next_start |
| TestFiles::test_without_a_choice_new_objects_go_to_the_file_of_the_page | a | tests/gui/quick/shared/files_test.py::TestFiles::test_without_a_choice_new_objects_go_to_the_file_of_the_page |
| TestFiles::test_file_state_has_the_pages_of_each_file | a | tests/gui/quick/shared/files_test.py::TestFiles::test_file_state_has_the_pages_of_each_file |
| TestFiles::test_highlighting_a_file_dims_the_objects_of_the_other_files | b | written: tests/gui/quick/flows/highlight_dims_the_plate_test.py::test_a_highlighted_file_dims_the_others_on_the_plate_until_an_object_of_another_is_selected (the items on the plate; the editor alone: tests/gui/quick/shared/files_test.py::TestFiles::test_highlighting_a_file_dims_the_objects_of_the_other_files) |
| TestFiles::test_selecting_an_object_of_another_file_ends_the_highlight | b | written: tests/gui/quick/flows/highlight_dims_the_plate_test.py::test_a_highlighted_file_dims_the_others_on_the_plate_until_an_object_of_another_is_selected (a click on the plate; the editor alone: tests/gui/quick/shared/files_test.py::TestFiles::test_selecting_an_object_of_another_file_ends_the_highlight) |
| TestHighlightComponent::test_the_jsonl_dims_the_objects_of_other_files | a | tests/gui/quick/shared/files_test.py::TestHighlightComponent::test_the_jsonl_dims_the_objects_of_other_files; tests/gui/quick/properties/page_jsonl_test.py::TestPageJsonl::test_the_jsonl_dims_the_objects_of_other_files_than_the_highlighted_one |
| TestHighlightComponent::test_selecting_an_object_dims_the_lines_of_other_files_but_not_the_preview | a | tests/gui/quick/shared/files_test.py::TestHighlightComponent::test_selecting_an_object_dims_the_lines_of_other_files_but_not_the_preview; properties/page_jsonl_test.py::TestPageJsonl::test_selecting_an_object_marks_its_line_and_dims_the_other_files |

### tests/gui/page_layout_editor/includes_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestIncludedObjects::test_included_objects_are_shown_but_cant_be_dragged | b | written: tests/gui/quick/shared/includes_test.py::TestIncludedObjects::test_included_objects_are_shown_but_cant_be_dragged |
| TestIncludedObjects::test_the_live_preview_sends_the_included_objects_too | b | written: tests/gui/quick/shared/includes_test.py::TestIncludedObjects::test_the_live_preview_sends_the_included_objects_too; flows/included_objects_test.py::test_live_preview_sends_the_included_objects_and_deletes_the_removed_instances |
| TestIncludedObjects::test_the_actions_leave_included_objects_alone_and_explain_why | b | written: tests/gui/quick/shared/includes_test.py::TestIncludedObjects::test_the_actions_leave_included_objects_alone_and_explain_why; flows/included_objects_test.py::test_the_keys_of_the_actions_leave_an_included_object_alone_and_say_why (Right, Ctrl+D, Ctrl+C, Delete; status bar + message next to the object) |
| TestIncludedObjects::test_the_properties_are_read_only_and_lead_to_the_part_and_the_directive | b | written: tests/gui/quick/properties/included_view_test.py::test_the_buttons_lead_to_the_part_and_the_include (the buttons clicked); the rows: tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_the_properties_are_read_only_and_lead_to_the_part_and_the_directive |
| TestIncludedObjects::test_a_var_edit_renders_the_instances_again_without_making_the_panel_again | b | written: tests/gui/quick/properties/included_view_test.py::test_typing_into_a_var_renders_the_instances_and_keeps_the_field (typed); one undo step while typing: tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_a_var_edit_renders_the_instances_again_and_keeps_the_rows |
| TestIncludedObjects::test_a_for_edit_adds_instances_and_keeps_the_selection | a | tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_a_for_edit_adds_instances_and_keeps_the_selection_and_the_field |
| TestIncludedObjects::test_an_invalid_value_is_shown_and_not_applied | a | tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_an_invalid_value_is_shown_and_not_applied |
| TestIncludedObjects::test_a_template_value | a | tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_a_template_value |
| TestIncludedObjects::test_a_name_is_added_to_the_vars_and_undo_removes_it | b | written: tests/gui/quick/properties/included_view_test.py::test_a_name_is_added_with_enter_and_removed_with_its_button (typed, Enter); JSON values and undo: tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_a_name_is_added_to_the_vars_and_undo_removes_it |
| TestIncludedObjects::test_an_invalid_name_is_shown_and_not_added | a | tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_an_invalid_name_is_shown_and_not_added (same parameters) |
| TestIncludedObjects::test_a_loop_variable_is_added_and_the_object_stays_selected | a | tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_a_loop_variable_is_added_and_the_object_stays_selected |
| TestIncludedObjects::test_removing_the_last_var_removes_the_vars_from_the_directive | b | written: tests/gui/quick/properties/included_view_test.py::test_a_name_is_added_with_enter_and_removed_with_its_button (the remove buttons clicked); the undo: tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_removing_the_last_var_removes_the_vars_from_the_directive |
| TestIncludedObjects::test_removing_a_name_that_the_part_needs_is_shown_and_not_applied | a | tests/gui/quick/properties/inspector_test.py::TestIncludedObjects::test_removing_a_name_that_the_part_needs_is_shown_and_not_applied |
| TestIncludedObjects::test_the_live_preview_deletes_the_removed_instances | b | written: tests/gui/quick/shared/includes_test.py::TestIncludedObjects::test_the_live_preview_deletes_the_removed_instances; flows/included_objects_test.py::test_live_preview_sends_the_included_objects_and_deletes_the_removed_instances (typed into the `for.id` field) |
| TestNestedVars::test_a_var_that_is_a_mapping_has_a_field_for_each_value | a | tests/gui/quick/properties/inspector_test.py::TestNestedVars::test_a_var_that_is_a_mapping_has_a_field_for_each_value |
| TestNestedVars::test_a_value_inside_of_a_mapping_is_removed | a | tests/gui/quick/properties/inspector_test.py::TestNestedVars::test_a_value_inside_of_a_mapping_is_removed |
| TestSharedInclude::test_a_directive_in_the_common_folder_is_marked_as_shared | a | tests/gui/quick/properties/inspector_test.py::TestSharedInclude::test_a_directive_in_the_common_folder_is_marked_as_shared |

### tests/gui/page_layout_editor/live_preview_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestLivePreview::test_turning_it_on_sends_the_page_and_shows_it | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_turning_it_on_sends_the_page_and_shows_it |
| TestLivePreview::test_an_edit_sends_only_the_changed_property | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_an_edit_sends_only_the_changed_property |
| TestLivePreview::test_fast_edits_are_coalesced_and_the_last_one_is_sent | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_fast_edits_are_coalesced_and_the_last_one_is_sent |
| TestLivePreview::test_removing_an_object_deletes_it | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_removing_an_object_deletes_it |
| TestLivePreview::test_a_page_that_was_sent_before_is_only_shown | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_a_page_that_was_sent_before_is_only_shown |
| TestLivePreview::test_changes_of_a_page_that_is_not_shown_are_sent_when_it_is | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_changes_of_a_page_that_is_not_shown_are_sent_when_it_is |
| TestLivePreview::test_objects_removed_from_a_page_that_is_not_shown_are_deleted_when_it_is | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_objects_removed_from_a_page_that_is_not_shown_are_deleted_when_it_is |
| TestLivePreview::test_a_page_the_editor_left_before_it_was_sent_is_not_sent | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_a_page_the_editor_left_before_it_was_sent_is_not_sent |
| TestLivePreview::test_forgotten_pages_are_sent_in_full_again | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_forgotten_pages_are_sent_in_full_again |
| TestLivePreview::test_clear_page_is_disabled_while_it_is_on | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_clear_page_is_disabled_while_it_is_on |
| TestLivePreview::test_stopping_silently_sends_nothing_more | a | tests/gui/quick/shared/live_preview_test.py::TestLivePreview::test_stopping_silently_sends_nothing_more |
| TestRestorePlate::test_restore_ends_live_preview_and_rebuilds_the_plate_from_its_files | a | tests/gui/quick/shared/live_preview_test.py::TestClearAndRestore::test_restore_ends_live_preview_and_rebuilds_the_plate_from_its_files |

### tests/gui/page_layout_editor/part_mode_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestPartMode::test_the_panel_asks_for_part_mode_where_only_the_instance_can_be_changed | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_edit_the_part_asks_for_part_mode_where_only_the_instance_can_be_changed; the button: tests/gui/quick/flows/parts_test.py::test_edit_the_part_from_the_properties |
| TestPartMode::test_only_the_objects_of_the_instance_are_shown_zoomed_to_fit_them_unless_the_page_is_shown | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_only_the_objects_of_the_instance_are_shown_unless_the_page_is_shown; zoom: tests/gui/quick/preview/part_test.py::test_a_part_tab_shows_its_instance_and_the_page_dimmed_on_request |
| TestPartMode::test_an_edit_in_the_instance_changes_every_instance_and_done_asks_to_close_the_tab | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_an_edit_in_the_instance_changes_every_instance_and_done_asks_to_close_the_tab |
| TestPartMode::test_another_instance_can_be_chosen | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_another_instance_can_be_chosen |
| TestPartMode::test_nudging_moves_the_objects_of_every_instance | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_nudging_moves_the_objects_of_every_instance |
| TestPartMode::test_using_pixels_asks_first_because_every_instance_gets_them | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_using_pixels_asks_first_because_every_instance_gets_them |
| TestPartMode::test_copying_is_refused | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_copying_is_refused |
| TestPartMode::test_the_objects_outside_of_the_instance_cant_be_selected | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_the_objects_outside_of_the_instance_cant_be_selected |
| TestPartMode::test_part_mode_shows_the_page_of_its_instance | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_part_mode_shows_the_page_of_its_instance |
| TestPartMode::test_pasting_into_the_part | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_pasting_into_the_part |
| TestPartMode::test_a_shared_part_says_which_devices_saving_changes | a | tests/gui/quick/shared/part_mode_test.py::TestPartMode::test_a_shared_part_says_which_devices_saving_changes |

### tests/gui/config_draft_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestWindow::test_another_device_shows_the_draft_of_a_shared_file_and_reverting_it_reverts_the_file | b | written: tests/gui/quick/shared/shared_file_draft_test.py::TestSharedFile::test_another_device_shows_the_draft_of_a_shared_file_and_reverting_it_reverts_the_file |
| TestSharedFiles::*, TestSaving::*, TestUndo::*, TestLoading::* (21 tests) | stays | Qt-free (gui/domain draft only) |

## The plate items, touches, preview images, choice editor (B)

### tests/gui/preview_items_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestPreviewItems::test_known_types_are_drawn | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_known_types_are_drawn |
| TestPreviewItems::test_a_bar_draws_the_track_and_an_indicator_with_its_own_color_inside_of_it | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_a_bar_draws_the_track_and_an_indicator_with_its_own_color_inside_of_it |
| TestPreviewItems::test_the_radius_of_a_bar_is_at_most_half_of_its_height | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_the_radius_of_a_bar_is_at_most_half_of_its_height |
| TestPreviewItems::test_every_type_gets_its_item | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_every_type_gets_its_item |
| TestPreviewItems::test_checkbox_ignores_w_and_h_and_shows_the_check_mark_when_checked | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_checkbox_ignores_w_and_h_and_shows_the_check_mark_when_checked |
| TestPreviewItems::test_arc_indicator_follows_its_value | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_arc_indicator_follows_its_value |
| TestPreviewItems::test_dropdown_shows_the_selected_option | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_dropdown_shows_the_selected_option |
| TestPreviewItems::test_roller_shows_rows_around_the_selected_option | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_roller_shows_rows_around_the_selected_option |
| TestPreviewItems::test_led_is_brighter_with_a_higher_value | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_led_is_brighter_with_a_higher_value |
| TestPreviewItems::test_spinner_draws_a_ring_and_a_segment | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_spinner_draws_a_ring_and_a_segment |
| TestPreviewItems::test_linemeter_activates_lines_up_to_its_value | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_linemeter_activates_lines_up_to_its_value |
| TestPreviewItems::test_gauge_labels_and_needle | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_gauge_labels_and_needle |
| TestPreviewItems::test_line_is_as_large_as_its_points_and_ignores_broken_ones | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_line_is_as_large_as_its_points_and_ignores_broken_ones |
| TestPreviewItems::test_qrcode_is_a_square_and_follows_its_text | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_qrcode_is_a_square_and_follows_its_text |
| TestPreviewItems::test_base_object_is_a_rounded_rectangle | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_base_object_is_a_rounded_rectangle |
| TestPreviewItems::test_tabview_shows_the_buttons_of_its_tabs | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_tabview_shows_the_buttons_of_its_tabs |
| TestPreviewItems::test_tab_is_not_drawn_itself_but_tabview_draws_its_button | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_tab_is_not_drawn_itself_but_tabview_draws_its_button |
| TestPreviewItems::test_objects_on_a_tab_are_drawn_on_its_page_only_while_it_is_active | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_objects_on_a_tab_are_drawn_on_its_page_only_while_it_is_active |
| TestPreviewItems::test_an_object_that_gets_a_tab_as_parent_moves_onto_it | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_an_object_that_gets_a_tab_as_parent_moves_onto_it |
| TestPreviewItems::test_button_matrix_splits_options_into_rows | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_button_matrix_splits_options_into_rows |
| TestPreviewItems::test_msgbox_has_a_button_for_every_option | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_msgbox_has_a_button_for_every_option |
| TestPreviewItems::test_color_picker_gradient_follows_its_mode_and_shows_its_color | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestItems::test_color_picker_gradient_follows_its_mode_and_shows_its_color |

### tests/gui/preview_parity_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestStates::test_the_state_of_an_object_follows_its_value_and_enabled | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestStates::test_the_state_of_an_object_follows_its_value_and_enabled |
| TestStates::test_the_properties_of_a_state_fall_back_to_the_less_specific_ones | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestStates::test_the_properties_of_a_state_fall_back_to_the_less_specific_ones |
| TestStates::test_the_default_theme_of_a_state_beats_the_property_of_a_less_specific_state | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestStates::test_the_default_theme_of_a_state_beats_the_property_of_a_less_specific_state |
| TestDefaultLook::test_a_button_without_style_is_a_blue_gradient_with_rounded_corners | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDefaultLook::test_a_button_without_style_is_a_blue_gradient_with_rounded_corners |
| TestDefaultLook::test_a_toggled_button_is_orange | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDefaultLook::test_a_toggled_button_is_orange |
| TestDefaultLook::test_a_label_has_no_background_by_default | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDefaultLook::test_a_label_has_no_background_by_default |
| TestDefaultLook::test_an_led_without_a_value_is_on_and_one_with_value_0_is_black | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDefaultLook::test_an_led_without_a_value_is_on_and_one_with_value_0_is_black |
| TestDefaultLook::test_an_image_without_a_file_is_a_placeholder | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDefaultLook::test_an_image_without_a_file_is_a_placeholder |
| TestGeometry::test_the_knob_of_a_switch_is_a_bit_wider_than_high_and_reaches_over_the_track | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_the_knob_of_a_switch_is_a_bit_wider_than_high_and_reaches_over_the_track |
| TestGeometry::test_the_padding_of_the_track_moves_the_knob_and_the_padding_of_the_knob_makes_it_bigger | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_the_padding_of_the_track_moves_the_knob_and_the_padding_of_the_knob_makes_it_bigger |
| TestGeometry::test_the_knob_of_a_slider_is_centered_on_its_value_between_the_paddings | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_the_knob_of_a_slider_is_centered_on_its_value_between_the_paddings |
| TestGeometry::test_a_vertical_bar_fills_from_the_bottom | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_a_vertical_bar_fills_from_the_bottom |
| TestGeometry::test_the_text_of_a_bar_is_not_drawn | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_the_text_of_a_bar_is_not_drawn |
| TestGeometry::test_a_label_grows_to_its_text_with_expand_and_break | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_a_label_grows_to_its_text_with_expand_and_break |
| TestGeometry::test_a_label_with_dots_ends_with_dots_instead_of_overflowing | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_a_label_with_dots_ends_with_dots_instead_of_overflowing |
| TestGeometry::test_a_message_box_is_in_the_middle_of_the_screen_whatever_its_position | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_a_message_box_is_in_the_middle_of_the_screen_whatever_its_position |
| TestGeometry::test_a_message_box_is_as_high_as_its_text_and_buttons_and_ignores_h | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_a_message_box_is_as_high_as_its_text_and_buttons_and_ignores_h |
| TestGeometry::test_a_roller_is_as_high_as_its_rows_if_it_has_them_and_else_as_high_as_it_says | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_a_roller_is_as_high_as_its_rows_if_it_has_them_and_else_as_high_as_it_says |
| TestGeometry::test_a_qr_code_takes_its_size_from_w_and_h_or_from_size | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestGeometry::test_a_qr_code_takes_its_size_from_w_and_h_or_from_size |
| TestBox::test_the_shadow_fades_out_around_the_edge_of_the_box | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestBox::test_the_shadow_fades_out_around_the_edge_of_the_box |
| TestBox::test_the_border_is_inside_of_the_box_and_can_be_limited_to_some_sides | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestBox::test_the_border_is_inside_of_the_box_and_can_be_limited_to_some_sides |
| TestBox::test_a_radius_is_at_most_half_of_the_short_side | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestBox::test_a_radius_is_at_most_half_of_the_short_side |
| TestTextAndShapes::test_text_is_set_in_pixels_of_the_font_size_and_has_the_lead_of_the_plate | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_text_is_set_in_pixels_of_the_font_size_and_has_the_lead_of_the_plate |
| TestTextAndShapes::test_text_in_a_size_that_is_not_built_into_the_plate_has_no_lead | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_text_in_a_size_that_is_not_built_into_the_plate_has_no_lead |
| TestTextAndShapes::test_text_in_another_font_starts_at_the_top_of_the_line | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_text_in_another_font_starts_at_the_top_of_the_line |
| TestTextAndShapes::test_text_is_drawn_in_the_fonts_of_the_plate_that_are_part_of_the_package | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_text_is_drawn_in_the_fonts_of_the_plate_that_are_part_of_the_package |
| TestTextAndShapes::test_a_truetype_font_file_of_the_device_is_drawn_in_its_font | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_truetype_font_file_of_the_device_is_drawn_in_its_font |
| TestTextAndShapes::test_lines_are_wrapped_at_words | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_lines_are_wrapped_at_words |
| TestTextAndShapes::test_a_checkbox_is_centered_in_its_height_and_its_box_follows_the_font | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_checkbox_is_centered_in_its_height_and_its_box_follows_the_font |
| TestTextAndShapes::test_a_checkbox_styles_its_background_with_every_part_but_the_box | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_checkbox_styles_its_background_with_every_part_but_the_box |
| TestTextAndShapes::test_a_dropdown_text_starts_at_the_top_left_and_its_symbol_follows_the_font | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_dropdown_text_starts_at_the_top_left_and_its_symbol_follows_the_font |
| TestTextAndShapes::test_a_roller_draws_its_border_over_the_selected_row_and_its_text_centered_in_every_row | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_roller_draws_its_border_over_the_selected_row_and_its_text_centered_in_every_row |
| TestTextAndShapes::test_a_linemeter_has_18_lines_and_the_lines_of_the_value_follow_the_indicator_width | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_linemeter_has_18_lines_and_the_lines_of_the_value_follow_the_indicator_width |
| TestTextAndShapes::test_a_button_matrix_ignores_val | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_button_matrix_ignores_val |
| TestTextAndShapes::test_a_spinner_turns | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_spinner_turns |
| TestTextAndShapes::test_a_qr_code_has_whole_pixel_modules_and_a_quiet_zone_of_two | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestTextAndShapes::test_a_qr_code_has_whole_pixel_modules_and_a_quiet_zone_of_two |
| TestDrawingHelpers::test_an_opacity_is_a_share_between_0_and_1 | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDrawingHelpers::test_an_opacity_is_a_share_between_0_and_1 |
| TestDrawingHelpers::test_the_selected_entry_of_an_object_is_its_val | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDrawingHelpers::test_the_selected_entry_of_an_object_is_its_val |
| TestDrawingHelpers::test_a_square_is_centered_in_the_larger_rect | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::TestDrawingHelpers::test_a_square_is_centered_in_the_larger_rect |

### tests/gui/preview_touch/buttons_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestPreviewTouch::test_a_button_looks_pressed_while_the_finger_is_on_it | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_button_looks_pressed_while_the_finger_is_on_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_button_loses_the_press_when_the_finger_leaves_it | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_button_loses_the_press_when_the_finger_leaves_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_releasing_a_button_runs_its_action | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_releasing_a_button_runs_its_action (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_json_action_runs_on_the_event | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_json_action_runs_on_the_event (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_an_action_sets_properties_of_other_objects | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_an_action_sets_properties_of_other_objects (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_toggle_button_changes_its_state_and_runs_no_action | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_toggle_button_changes_its_state_and_runs_no_action (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_the_draft_is_not_changed_by_touching | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_the_draft_is_not_changed_by_touching (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_label_is_not_touched_unless_it_is_clickable | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_label_is_not_touched_unless_it_is_clickable (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_switch_toggles_on_release_wherever_the_finger_is | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_switch_toggles_on_release_wherever_the_finger_is (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_the_knob_of_a_switch_moves_to_the_other_end_in_its_anim_time | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_the_knob_of_a_switch_moves_to_the_other_end_in_its_anim_time (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_switch_with_anim_time_0_does_not_animate | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_switch_with_anim_time_0_does_not_animate (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_checkbox_toggles | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_checkbox_toggles (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_slider_follows_the_finger_and_keeps_it_when_the_finger_leaves | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_slider_follows_the_finger_and_keeps_it_when_the_finger_leaves (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_range_slider_moves_the_knob_nearer_to_the_finger_up_to_the_other_one | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_range_slider_moves_the_knob_nearer_to_the_finger_up_to_the_other_one (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_slider_value_does_not_go_below_its_start_value | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_slider_value_does_not_go_below_its_start_value (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_a_group_follows_a_switch_on_the_page | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_a_group_follows_a_switch_on_the_page (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_the_draft_wins_when_it_changes_a_touched_value | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_the_draft_wins_when_it_changes_a_touched_value (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_reset_shows_the_draft_again | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_reset_shows_the_draft_again (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTouch::test_edit_mode_does_not_react_to_the_mouse_as_a_finger | a | tests/gui/quick/preview/touch_test.py::TestTouch::test_edit_mode_does_not_react_to_the_mouse_as_a_finger (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewLook::test_a_pressed_button_has_the_pressed_colors_of_the_theme | a | tests/gui/quick/preview/touch_test.py::TestLook::test_a_pressed_button_has_the_pressed_colors_of_the_theme (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewButtonMatrix::test_the_button_under_the_finger_is_pressed_and_follows_it | a | tests/gui/quick/preview/touch_test.py::TestButtonMatrix::test_the_button_under_the_finger_is_pressed_and_follows_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewButtonMatrix::test_a_released_button_of_a_toggling_matrix_is_checked_and_released_again_unchecked | a | tests/gui/quick/preview/touch_test.py::TestButtonMatrix::test_a_released_button_of_a_toggling_matrix_is_checked_and_released_again_unchecked (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewButtonMatrix::test_with_one_check_only_the_last_button_is_checked_and_it_is_the_value | a | tests/gui/quick/preview/touch_test.py::TestButtonMatrix::test_with_one_check_only_the_last_button_is_checked_and_it_is_the_value (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewButtonMatrix::test_a_matrix_without_toggle_checks_nothing | a | tests/gui/quick/preview/touch_test.py::TestButtonMatrix::test_a_matrix_without_toggle_checks_nothing (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |

### tests/gui/preview_touch/color_picker_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestPreviewColorPicker::test_the_color_follows_the_finger_on_the_ring | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_the_color_follows_the_finger_on_the_ring (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_the_knob_follows_the_finger_around_the_ring | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_the_knob_follows_the_finger_around_the_ring (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_the_middle_of_the_disc_changes_nothing_and_a_long_press_there_switches_the_mode | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_the_middle_of_the_disc_changes_nothing_and_a_long_press_there_switches_the_mode (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_a_finger_that_moves_in_the_middle_of_the_disc_rests_anew | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_a_finger_that_moves_in_the_middle_of_the_disc_rests_anew (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_a_color_picker_with_mode_fixed_keeps_its_mode | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_a_color_picker_with_mode_fixed_keeps_its_mode (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_after_the_mode_changed_the_finger_changes_nothing_until_it_is_let_go | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_after_the_mode_changed_the_finger_changes_nothing_until_it_is_let_go (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_a_double_click_puts_the_hue_back_to_0 | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_a_double_click_puts_the_hue_back_to_0 (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_two_presses_further_apart_are_no_double_click | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_two_presses_further_apart_are_no_double_click (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_a_finger_that_rests_on_a_bar_switches_the_mode_after_800_ms | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_a_finger_that_rests_on_a_bar_switches_the_mode_after_800_ms (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_a_touch_outside_the_circle_is_not_a_touch | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_a_touch_outside_the_circle_is_not_a_touch (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewColorPicker::test_the_finger_can_leave_the_ring_while_dragging | a | tests/gui/quick/preview/touch_test.py::TestColorPicker::test_the_finger_can_leave_the_ring_while_dragging (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewSelectorGroups::test_a_dropdown_makes_the_group_follow | a | tests/gui/quick/preview/touch_test.py::TestSelectorGroups::test_a_dropdown_makes_the_group_follow (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |

### tests/gui/preview_touch/containers_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestPreviewMessageBox::test_a_pressed_button_looks_pressed_and_releasing_it_closes_the_box | a | tests/gui/quick/preview/touch_test.py::TestMessageBox::test_a_pressed_button_looks_pressed_and_releasing_it_closes_the_box (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewMessageBox::test_the_box_stays_if_the_finger_is_let_go_beside_the_buttons | a | tests/gui/quick/preview/touch_test.py::TestMessageBox::test_the_box_stays_if_the_finger_is_let_go_beside_the_buttons (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewMessageBox::test_the_button_under_the_finger_at_the_release_is_the_one_that_closes_the_box | a | tests/gui/quick/preview/touch_test.py::TestMessageBox::test_the_button_under_the_finger_at_the_release_is_the_one_that_closes_the_box (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewMessageBox::test_the_text_of_the_box_does_not_close_it | a | tests/gui/quick/preview/touch_test.py::TestMessageBox::test_the_text_of_the_box_does_not_close_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewMessageBox::test_reset_brings_the_box_back | a | tests/gui/quick/preview/touch_test.py::TestMessageBox::test_reset_brings_the_box_back (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_releasing_a_tab_button_makes_its_tab_active | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_releasing_a_tab_button_makes_its_tab_active (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_a_pressed_tab_button_is_not_active_until_released | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_a_pressed_tab_button_is_not_active_until_released (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_the_indicator_moves_to_the_active_tab_in_the_anim_time | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_the_indicator_moves_to_the_active_tab_in_the_anim_time (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_a_tabview_with_anim_time_0_moves_the_indicator_at_once | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_a_tabview_with_anim_time_0_moves_the_indicator_at_once (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_swiping_the_content_past_the_middle_shows_the_next_tab | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_swiping_the_content_past_the_middle_shows_the_next_tab (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_the_content_can_be_swiped_outside_of_the_tabview | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_the_content_can_be_swiped_outside_of_the_tabview (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_a_short_swipe_keeps_the_tab | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_a_short_swipe_keeps_the_tab (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_an_object_on_the_active_tab_is_touched_only_inside_of_the_tab | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_an_object_on_the_active_tab_is_touched_only_inside_of_the_tab (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewTabview::test_switching_the_tab_shows_its_objects | a | tests/gui/quick/preview/touch_test.py::TestTabview::test_switching_the_tab_shows_its_objects (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |

### tests/gui/preview_touch/lists_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestPreviewDropdown::test_touching_a_dropdown_opens_its_list_and_touching_it_again_closes_it | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_touching_a_dropdown_opens_its_list_and_touching_it_again_closes_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_the_dropdown_looks_pressed_while_the_finger_is_on_it | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_the_dropdown_looks_pressed_while_the_finger_is_on_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_a_row_of_the_list_is_selected_on_release_and_the_list_closes | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_a_row_of_the_list_is_selected_on_release_and_the_list_closes (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_a_row_is_not_selected_when_the_finger_leaves_the_list | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_a_row_is_not_selected_when_the_finger_leaves_the_list (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_a_press_somewhere_else_closes_the_list_without_changing_the_value | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_a_press_somewhere_else_closes_the_list_without_changing_the_value (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_the_open_list_is_over_the_objects_below_it | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_the_open_list_is_over_the_objects_below_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_dragging_the_list_scrolls_it_and_selects_nothing | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_dragging_the_list_scrolls_it_and_selects_nothing (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_the_list_scrolls_no_further_than_its_last_row_and_opens_at_the_selected_row_again | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_the_list_scrolls_no_further_than_its_last_row_and_opens_at_the_selected_row_again (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewDropdown::test_the_list_opens_above_without_room_below_and_is_hit_there | a | tests/gui/quick/preview/touch_test.py::TestDropdown::test_the_list_opens_above_without_room_below_and_is_hit_there (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_a_click_on_a_row_selects_it_and_the_rows_move_to_it | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_a_click_on_a_row_selects_it_and_the_rows_move_to_it (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_dragging_moves_the_rows_and_letting_go_selects_the_nearest_option | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_dragging_moves_the_rows_and_letting_go_selects_the_nearest_option (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_the_rows_move_in_the_anim_time_of_the_roller | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_the_rows_move_in_the_anim_time_of_the_roller (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_a_roller_with_anim_time_0_moves_the_rows_at_once | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_a_roller_with_anim_time_0_moves_the_rows_at_once (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_a_flicked_roller_keeps_moving_after_it_is_let_go | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_a_flicked_roller_keeps_moving_after_it_is_let_go (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_a_roller_stops_at_its_last_option | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_a_roller_stops_at_its_last_option (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_a_roller_in_infinite_mode_wraps_around | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_a_roller_in_infinite_mode_wraps_around (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |
| TestPreviewRoller::test_the_selected_band_looks_pressed_while_touched | a | tests/gui/quick/preview/touch_test.py::TestRoller::test_the_selected_band_looks_pressed_while_touched (the same test with `PlateHost` as the plate; the touch logic is in the shared items/`PlateObjects`/`Indev`. The widget-only part is the mouse that drives the finger: preview/window_test.py::test_a_click_in_interact_mode_touches_the_plate and preview/plate_and_bars_test.py::test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves) |

### tests/gui/openhasp_widgets_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestOpenHaspWidgets::test_button_text_follows_its_data | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestOpenHaspWidgets::test_label_text_can_become_empty | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestOpenHaspWidgets::test_a_placeholder_is_shown_with_an_example_value | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestOpenHaspWidgets::test_label_text_keeps_its_spaces_in_the_preview | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestOpenHaspWidgets::test_label_text_starts_at_the_top_whatever_the_height | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestOpenHaspWidgets::test_label_text_has_no_margin_around_it | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestOpenHaspWidgets::test_switch_value_and_position_follow_its_data | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestOpenHaspWidgets::test_style_reads_the_property_of_a_part | d | item classes of `openhasp_widgets/*` (label, button, switch), shared by `PlateHost` |
| TestTemplateCompleter::test_suggestion_html_highlights_matched_characters_and_escapes | b | written: tests/gui/quick/properties/template_suggestions_test.py::test_a_suggestion_marks_the_matched_characters_and_shows_the_value_as_written (found: the value was drawn as rich text; fixed with `textFormat: Text.PlainText` in TemplateField.qml) |
| TestTemplateCompleter::test_choosing_a_variable_inserts_it_at_the_cursor_and_keeps_the_text | b | written: tests/gui/quick/properties/template_suggestions_test.py::test_choosing_a_variable_inserts_it_at_the_cursor_and_keeps_the_text |
| TestPagePreviewWidget::test_click_in_interact_mode_starts_a_ripple_on_the_plate_only | b | written: tests/gui/quick/preview/plate_and_bars_test.py::test_a_click_in_interact_mode_starts_a_ripple_on_the_plate_only |
| TestPagePreviewWidget::test_fast_clicks_start_one_ripple_each | b | written: tests/gui/quick/preview/plate_and_bars_test.py::test_fast_clicks_start_one_ripple_each (found: the second press of a double click was pressed twice; fixed in `PlateCanvas.mouseDoubleClickEvent`) |
| TestPagePreviewWidget::test_no_ripple_in_edit_mode | b | written: tests/gui/quick/preview/plate_and_bars_test.py::test_no_ripple_in_edit_mode |
| TestPagePreviewWidget::test_the_fitted_plate_is_fully_visible_and_not_covered_by_the_floating_bars | b | written: tests/gui/quick/preview/plate_and_bars_test.py::test_the_fitted_plate_is_fully_visible_and_not_covered_by_the_floating_bars (wide and narrowest window) |
| TestPagePreviewWidget::test_the_preview_stays_as_wide_as_a_floating_bar_that_gets_wider | b | written: tests/gui/quick/preview/plate_and_bars_test.py::test_the_fitted_plate_is_fully_visible_and_not_covered_by_the_floating_bars[0]: Quick keeps the bars whole the other way round (the edit bar drops its texts below `stage.roomy`, the page bar goes above the zoom bar); checked at the narrowest window |
| TestPagePreviewWidget::test_cursor_plate_position_is_on_the_grid_and_only_over_the_plate | b | written: tests/gui/quick/preview/plate_and_bars_test.py::test_the_point_under_the_mouse_is_on_the_grid_and_only_over_the_plate (+ preview/view_test.py::test_the_mouse_on_a_floating_bar_is_not_over_the_plate) |
| TestImageItem::test_outline_is_drawn_outside_of_the_object | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_no_outline_without_a_width | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_placeholder_has_the_radius_of_the_object | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_png_is_drawn_in_its_size_and_cut_off_by_the_object | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_binary_image_keeps_transparent_pixels_and_ignores_zoom | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_png_follows_its_zoom | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_file_that_can_not_be_read_shows_the_placeholder | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_image_from_a_url_shows_the_placeholder | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |
| TestImageItem::test_data_change_reloads_the_image | d | `openhasp_widgets/image.py` (`HaspImageItem`), shared by `PlateHost` |

### tests/gui/preview_device_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| test_the_preview_is_as_close_to_the_plate_as_it_was | d | the items (`openhasp_widgets/*`, `PlateObjects`) move; `render` uses `PagePreviewWidget` only as the holder of the scene. Also run through `PlateHost`: tests/gui/quick/preview/plate_items_test.py::test_the_preview_is_as_close_to_the_plate_as_it_was (imported; the baseline is never written from there) |

### tests/gui/preview_image_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestRenderPages::test_every_page_in_the_resolution_of_the_plate | d | `preview_image.render_pages` of the `preview` CLI command moves (Quick is compared with it: preview/window_test.py::test_the_plate_looks_like_the_widget_preview) |
| TestRenderPages::test_chosen_pages_scaled | d | `preview_image.render_pages` of the `preview` CLI command moves (Quick is compared with it: preview/window_test.py::test_the_plate_looks_like_the_widget_preview) |

### tests/gui/property_choice_editor_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| test_the_values_with_their_meaning_and_the_current_one | b | written: tests/gui/quick/properties/choice_field_test.py::test_the_values_with_their_meaning_and_the_current_one (texts also tests/gui/inspector_test.py::test_the_values_of_a_choice_with_their_meaning_and_the_current_one, Qt-free) |
| test_choosing_a_value_writes_it_with_its_type | b | written: tests/gui/quick/properties/choice_field_test.py::test_choosing_a_value_writes_it_with_its_type (an int, by a click in the open list; a str: tests/gui/quick/properties/inspector_test.py::TestProperties::test_a_choice_writes_the_value_with_its_type) |
| test_a_value_written_another_way_is_found | a | tests/gui/inspector_test.py::test_a_value_of_a_choice_written_another_way_is_found (`choice_texts`, Qt-free, which the Quick `Inspector` row and `setChoice` use; the same three cases) |
| test_the_long_meanings_dont_widen_the_panel_but_show_in_the_open_list | b | written: tests/gui/quick/properties/choice_field_test.py::test_the_long_meanings_dont_widen_the_panel_but_show_in_the_open_list (found: the open list was narrower than its widest entry by its padding; fixed in OhcmStyle/ComboBox.qml) |
| test_a_value_the_plate_doesnt_take_stays_and_is_marked | b | written: tests/gui/quick/properties/choice_field_test.py::test_a_value_the_plate_doesnt_take_stays_and_is_marked (+ tests/gui/inspector_test.py::test_a_value_the_plate_doesnt_take_stays_first_and_is_marked) |

## The code editor (C1)

Abbreviations of the quick test files (all under `tests/gui/quick/code/`):
`E` = `editor_parity_test.py` (new), `V` = `view_parity_test.py` (new), `S` = `source_tabs_parity_test.py` (new),
`FE` = `file_editor_test.py`, `LH` = `links_and_hover_test.py`, `CP` = `color_picker_test.py`, `CV` = `code_view_test.py`.

### tests/gui/code_editor/colors_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestColorSwatches::test_colors_of_a_line_are_its_color_strings_and_templates_rendering_to_colors | b | written: `E::TestColorsOfLines::test_the_swatch_has_color_strings_and_templates_rendering_to_colors` |
| TestColorSwatches::test_swatches_are_painted_in_the_gutter | b | written: `V::TestPainted::test_swatches_are_painted_in_the_gutter` |
| TestFlash::test_lines_are_highlighted_for_a_moment | b | written: `E::TestFlash::test_lines_are_highlighted_for_a_moment` |
| TestFlash::test_typing_clicking_or_a_reload_end_the_highlight | b | typing: `FE::TestMarks::test_lines_are_flashed_until_typing`; written: `E::TestFlash::test_a_click_or_a_reload_end_the_highlight` |
| TestColorPicker::test_finds_the_color_under_the_mouse | a | `CP::test_the_color_string_under_the_mouse` |
| TestColorPicker::test_ctrl_click_opens_the_picker_and_edits_the_text | a | `CP::test_ctrl_click_opens_the_picker_and_it_edits_the_text` (case kept, rest of the line untouched, one undo step) |
| TestColorPicker::test_the_style_of_the_color_is_kept | a | `CP::test_the_quotes_and_the_style_of_the_color_are_kept` |
| TestColorPicker::test_the_text_of_the_picker_follows_typing | a | `CP::test_ctrl_click_opens_the_picker_and_it_edits_the_text` (types `#336699`, then `#33` changes nothing) |
| TestColorPicker::test_the_wheel_changes_the_color | a | `CP::test_ctrl_click_opens_the_picker_and_it_edits_the_text` (a step of the hue changes the color); the ring is a hue bar in Quick (docs Log 2026-12-06, part 2) |
| TestColorPicker::test_escape_closes_the_picker | a | `CP::test_esc_goes_back_to_the_color_from_before` |

### tests/gui/code_editor/highlighter_test.py

The highlighter itself is `gui/qtcore/highlighter.py`; these tests ran it through the widget editor and the widget wrapper, the
new ones through the highlighter of the Quick view (`ViewHighlighter`).

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestDirectiveKeys::test_vars_and_for_before_the_include_of_a_one_line_object | b | written: `E::TestSyntaxColors::test_vars_and_for_before_the_include_of_a_one_line_object` |
| TestDirectiveKeys::test_vars_and_for_before_the_include_of_a_multi_line_object | b | written: `E::TestSyntaxColors::test_vars_and_for_before_the_include_of_a_multi_line_object` |
| TestDirectiveKeys::test_adding_or_removing_the_include_below_changes_the_keys_above | b | written: `E::TestSyntaxColors::test_adding_or_removing_the_include_below_changes_the_keys_above` |
| TestDirectiveKeys::test_a_new_theme_keeps_the_directive_keys | b | written: `E::TestSyntaxColors::test_a_new_theme_keeps_the_directive_keys` |

### tests/gui/code_editor/links_and_docs_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestLinksAndDocs::test_ctrl_click_on_a_reference | a | `LH::TestLinks::test_ctrl_click_on_a_reference` |
| TestLinksAndDocs::test_ctrl_click_on_a_part_of_a_variable | a | `LH::TestLinks::test_ctrl_click_on_a_part_of_a_variable` |
| TestLinksAndDocs::test_hovering_with_ctrl_underlines_the_reference | a | `LH::TestLinks::test_hovering_with_ctrl_underlines_the_reference` (the pointing hand is bound to `overLink` in `FileEditorView.qml`) |
| TestLinksAndDocs::test_the_current_line_does_not_hide_the_color_of_a_color_string | b | written: `V::TestPainted::test_the_line_of_the_cursor_does_not_hide_the_color_of_a_color_string` |
| TestLinksAndDocs::test_a_hint_dims_the_text_but_not_a_color_string | b | written: `E::TestSyntaxColors::test_a_hint_dims_the_text_but_not_a_color_string` |
| TestLinksAndDocs::test_hover_card_explains_a_placeholder | b | written: `E::TestHoverCard::test_card_explains_a_placeholder` |
| TestLinksAndDocs::test_placeholder_has_its_own_color | b | written: `E::TestSyntaxColors::test_placeholder_has_its_own_color` |
| TestLinksAndDocs::test_hover_card_explains_the_default_properties_of_the_theme | b | written: `E::TestHoverCard::test_card_explains_the_default_properties_of_the_theme` |
| TestLinksAndDocs::test_pressing_ctrl_keeps_the_hover_card_so_its_text_can_be_copied | b | written: `E::TestHoverCard::test_moving_the_cursor_and_ctrl_alone`; selecting the card's text: `CV::TestOverlays::test_the_card_of_the_hover_shows_above_the_property` |
| TestLinksAndDocs::test_hover_card_shows_after_a_short_delay | b | delay: `LH::TestHover::test_the_card_shows_after_a_short_delay_above_the_property_with_the_issues`; kind and link written: `E::TestHoverCard::test_the_card_says_what_kind_of_name_it_explains_and_links_the_docs` |
| TestLinksAndDocs::test_hover_card_is_above_the_property | a | `CV::TestOverlays::test_the_card_of_the_hover_shows_above_the_property` (also `V::TestHoverCardPlace::test_above_the_property_if_there_is_room`) |
| TestLinksAndDocs::test_hover_card_is_below_if_there_is_no_room_above | b | written: `V::TestHoverCardPlace::test_below_if_there_is_no_room_above_and_never_on_the_property` |
| TestLinksAndDocs::test_hover_card_never_covers_the_property | b | written: same test (the card is an item of the window's overlay, not of the editor, so it isn't squeezed by a small editor) |
| TestLinksAndDocs::test_hover_card_is_not_a_window | a | the autouse `no_popups` fixture in every quick test that shows the card, e.g. `CV::TestOverlays::test_the_card_of_the_hover_shows_above_the_property` |
| TestLinksAndDocs::test_hover_card_stays_while_the_mouse_is_on_it | a | `LH::TestHover::test_the_card_stays_while_the_mouse_is_on_it_and_goes_after_it_left` |
| TestLinksAndDocs::test_hover_card_goes_away_after_the_mouse_left_the_property | b | written: `E::TestHoverCard::test_the_card_goes_away_after_the_mouse_left_the_property` |
| TestLinksAndDocs::test_hover_card_moves_to_the_next_property | b | written: `E::TestHoverCard::test_the_card_moves_to_the_next_property` |
| TestLinksAndDocs::test_hover_card_goes_away_when_typing_or_clicking | a | `LH::TestHover::test_the_card_goes_away_when_typing_or_clicking` (a key that only moves the cursor: `E::TestHoverCard::test_moving_the_cursor_and_ctrl_alone`) |
| TestLinksAndDocs::test_card_content_of_a_property | b | `LH::TestHover::test_card_content_of_a_property` + written: `E::TestHoverCard::test_card_content_of_parts_states_and_commands` (src, state, part, a .cmd line) |
| TestLinksAndDocs::test_card_content_of_a_variable_is_its_value | b | `LH::TestHover::test_card_content_of_a_variable_is_its_value` + written: `E::TestHoverCard::test_card_of_a_part_of_a_variable_is_its_value` |
| TestLinksAndDocs::test_values_are_shown_after_the_line_when_asked_for | b | `LH::TestHover::test_values_are_shown_after_the_line_when_asked_for` + written (rendered once until refreshed): `E::TestHoverCard::test_values_after_the_lines_are_rendered_once_until_refreshed` |
| TestLinksAndDocs::test_card_shows_issues_with_the_explanation | a | `LH::TestHover::test_the_card_shows_after_a_short_delay_above_the_property_with_the_issues` |
| TestDirectives::test_the_keys_of_a_directive_have_their_own_color | b | written: `E::TestSyntaxColors::test_the_keys_of_a_directive_have_their_own_color` |
| TestDirectives::test_the_path_of_an_include_is_completed | b | written: `E::TestCompletionDetails::test_the_path_of_an_include_is_completed` |
| TestDirectives::test_a_run_of_a_cmd_file_completes_the_command_and_the_file | b | written: `E::TestCompletionDetails::test_a_run_of_a_cmd_file_completes_the_command_and_the_file` |
| TestDirectives::test_an_object_of_a_cmd_file_gets_the_properties_of_its_type | b | written: `E::TestCompletionDetails::test_an_object_of_a_cmd_file_gets_the_properties_of_its_type` |
| TestDirectives::test_a_directive_offers_its_keys_with_their_explanation | b | written: `E::TestCompletionDetails::test_a_directive_offers_its_keys_with_their_explanation` |
| TestDirectives::test_ctrl_click_on_the_path_of_an_include | a | `LH::TestLinks::test_ctrl_click_on_the_path_of_an_include` |

### tests/gui/code_editor/typing_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestText::test_set_text_is_no_edit | a | `FE::TestText::test_set_text_is_no_edit` |
| TestText::test_set_text_keeps_the_cursor | a | `FE::TestText::test_set_text_keeps_the_cursor` |
| TestText::test_go_to_beyond_the_end_goes_to_the_last_line | a | `FE::TestText::test_go_to_beyond_the_end_goes_to_the_last_line` |
| TestText::test_issues_are_found | a | `FE::TestText::test_issues_are_found_and_marked` |
| TestText::test_issues_are_updated_after_typing | a | `FE::TestText::test_issues_are_updated_after_typing` (the delay: `CV::TestProblems::test_nothing_of_an_editor_runs_after_its_tab_closed_or_the_window`, the timer) |
| TestTyping::test_brackets_and_quotes_are_closed | a | `FE::TestTyping::test_brackets_and_quotes_are_closed` |
| TestTyping::test_closing_character_is_typed_over | a | `FE::TestTyping::test_closing_character_is_typed_over` |
| TestTyping::test_backspace_removes_the_pair | a | `FE::TestTyping::test_backspace_removes_the_pair` |
| TestTyping::test_no_pair_in_front_of_a_word | a | `FE::TestTyping::test_no_pair_in_front_of_a_word` |
| TestTyping::test_selection_is_wrapped | a | `FE::TestTyping::test_selection_is_wrapped` |
| TestTyping::test_enter_keeps_the_indentation | a | `FE::TestTyping::test_enter_keeps_the_indentation` |
| TestTyping::test_enter_between_brackets_opens_a_block | a | `FE::TestTyping::test_enter_between_brackets_opens_a_block` |
| TestTyping::test_tab_indents_to_the_next_stop | b | written: `E::TestTypingDetails::test_tab_indents_to_the_next_stop` |
| TestTyping::test_tab_and_backtab_on_lines | b | `FE::TestTyping::test_tab_and_backtab` + written: `E::TestTypingDetails::test_backtab_without_indentation_changes_nothing` |
| TestTyping::test_comment_and_duplicate | a | `FE::TestTyping::test_comment_and_duplicate` |
| TestTyping::test_shortcuts_emit_signals | a | `FE::TestTyping::test_shortcuts_emit_signals` |
| TestCompletion::test_property_names | a | `FE::TestCompletion::test_property_names` (in the window: `CV::TestOverlays::test_the_completion_list_follows_typing_and_enter_chooses`) |
| TestCompletion::test_a_key_is_completed_before_its_quote | a | `FE::TestCompletion::test_a_key_is_completed_before_its_quote` |
| TestCompletion::test_text_values_start_inside_their_quotes | b | written: `E::TestCompletionDetails::test_text_values_start_inside_their_quotes` |
| TestCompletion::test_the_quote_that_was_closed_for_us_is_not_doubled | a | `FE::TestCompletion::test_the_quote_that_was_closed_for_us_is_not_doubled` |
| TestCompletion::test_the_values_of_a_property | a | `FE::TestCompletion::test_the_values_of_a_property` |
| TestCompletion::test_the_values_show_after_a_property_is_chosen | b | written: `E::TestCompletionDetails::test_the_values_show_after_a_property_is_chosen` |
| TestCompletion::test_nothing_before_the_quote_outside_of_objects | b | written: `E::TestCompletionDetails::test_nothing_before_the_quote_outside_of_objects` |
| TestCompletion::test_variables | a | `FE::TestCompletion::test_variables` |
| TestCompletion::test_a_chosen_variable_replaces_the_name_at_the_cursor_and_keeps_the_text | a | `FE::TestCompletion::test_a_chosen_variable_replaces_the_name_at_the_cursor_and_keeps_the_text` |
| TestCompletion::test_only_the_properties_of_the_type_of_the_object | a | `FE::TestCompletion::test_only_the_properties_of_the_type_of_the_object` |
| TestCompletion::test_explanation_of_the_highlighted_entry_next_to_the_list | b | written: `E::TestCompletionDetails::test_the_explanation_of_the_highlighted_entry` (name, text, kind, gone with the list) and `V::TestCompletionHelp::test_the_explanation_shows_beside_the_list_only_if_there_is_room` (beside the list) |
| TestCompletion::test_explanation_follows_the_highlighted_entry | a | `FE::TestCompletion::test_the_list_is_moved_with_the_keys_and_explained` |
| TestCompletion::test_no_explanation_without_room_next_to_the_list | b | written: `V::TestCompletionHelp::test_the_explanation_shows_beside_the_list_only_if_there_is_room` |
| TestCompletion::test_no_explanation_for_variables | a | `FE::TestCompletion::test_variables` (`help.shown` is false) |
| TestCompletion::test_placeholders_in_a_text | b | `FE::TestCompletion::test_placeholders_in_a_text` + written (help, cursor after it): `E::TestCompletionDetails::test_a_chosen_placeholder_puts_the_cursor_after_it` |
| TestCompletion::test_no_placeholders_in_other_properties | a | `FE::TestCompletion::test_nothing_to_complete` (`{"w": "%`) |
| TestCompletion::test_nothing_to_complete | a | `FE::TestCompletion::test_nothing_to_complete` |

### tests/gui/code_editor/view_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestSearch::test_find_next_wraps | a | `FE::TestSearch::test_find_next_wraps` |
| TestSearch::test_options | b | `FE::TestSearch::test_options_and_no_match` + written (empty search): `E::TestSearchDetails::test_an_empty_search_is_valid_and_finds_nothing` |
| TestSearch::test_no_match | b | `FE::TestSearch::test_options_and_no_match` + written (backwards): `E::TestSearchDetails::test_an_empty_search_is_valid_and_finds_nothing` |
| TestSearch::test_replace | a | `FE::TestSearch::test_replace` |
| TestSearch::test_replace_without_search | b | written: `E::TestSearchDetails::test_replace_without_search` |
| TestAppearance::test_zoom_and_options | b | written: `V::TestOptions::test_zoom_and_its_reset`, `V::TestOptions::test_wrapping_and_whitespace_apply_to_open_and_new_tabs`, `V::TestOptions::test_the_gutter_has_room_for_the_line_numbers`; the theme: `CV::TestThemes::test_light` |
| TestAppearance::test_matching_brackets_are_marked | b | `FE::TestMarks::test_matching_brackets_are_marked` + written: `E::TestBracketsDetails::test_at_the_end_of_the_text_and_not_closed` |
| TestAppearance::test_matching_brackets_over_several_lines | b | written: `E::TestBracketsDetails::test_over_several_lines` |
| TestAppearance::test_matching_brackets_follow_typing | b | written: `E::TestBracketsDetails::test_they_follow_typing` |
| TestFolding::test_fold_hides_the_lines_between_the_brackets | a | `FE::TestFolding::test_fold_shows_a_placeholder_and_keeps_the_file` (folding is a projection, not hidden blocks: Decisions 2026-12-05) |
| TestFolding::test_toggle_and_all | a | `FE::TestFolding::test_toggle_and_all` |
| TestFolding::test_fold_and_unfold_at_cursor | b | written: `E::TestFoldingDetails::test_fold_and_unfold_at_the_cursor` |
| TestFolding::test_keys | a | `FE::TestFolding::test_keys` |
| TestFolding::test_cursor_moving_into_a_fold_opens_it | a | `FE::TestFolding::test_going_into_a_fold_opens_it` |
| TestFolding::test_clicking_the_gutter | b | written: `code/find_and_gutter_test.py::test_a_click_on_the_gutter_folds_only_a_row_with_a_fold` (a row without a fold and below the text fold nothing); folding and unfolding: `CV::TestFoldingInTheWindow::test_a_click_on_the_marker_folds_the_object` |
| TestFolding::test_editing_the_line_count_unfolds | a | `FE::TestFolding::test_editing_the_lines_of_a_fold_unfolds_it` |
| TestFolding::test_other_languages_have_nothing_to_fold | a | `FE::TestFolding::test_other_languages_have_nothing_to_fold` |
| TestObjectAtCursor::test_signal_follows_the_cursor | b | `FE::TestObjectAtCursor::test_signal_follows_the_cursor` + written: `E::TestObjectsDetails::test_no_object_in_an_empty_text` |
| TestObjectAtCursor::test_object_at_cursor_follows_typing | b | written: `E::TestObjectsDetails::test_object_at_cursor_follows_typing` |
| TestObjectAtCursor::test_object_at_cursor_in_a_nested_object | b | `FE::TestObjectAtCursor::test_object_at_cursor_in_a_nested_object` + written: `E::TestObjectsDetails::test_the_value_of_a_key_over_several_lines` |
| TestFormatAndRename::test_format_document_is_one_undo_step | a | `FE::TestFormatAndRename::test_format_document_is_one_undo_step` |
| TestFormatAndRename::test_format_with_the_keys | a | `FE::TestFormatAndRename::test_format_with_the_keys` |
| TestFormatAndRename::test_rename_id | a | `FE::TestFormatAndRename::test_rename_id` |
| TestFormatAndRename::test_rename_reports_why_not | b | `FE::TestFormatAndRename::test_rename_id` (already used) + written: `E::TestRenameDetails::test_rename_without_an_object` |
| TestFormatAndRename::test_rename_key | a | `FE::TestTyping::test_shortcuts_emit_signals` (Shift+F6); end to end written: `S::TestRenameId::test_the_keys_and_the_menu_rename` |
| TestFormatAndRename::test_context_menu_actions | b | written: `V::TestContextMenu::test_the_actions_of_the_text` |

### tests/gui/source_editor_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestOpen::test_nothing_is_open_at_first | b | written: `S::TestOpen::test_nothing_is_open_at_first` (the placeholder: `CV::TestTabs::test_nothing_open_shows_the_placeholder`) |
| TestOpen::test_open_files_in_tabs | b | `CV::TestTabs::test_a_file_opens_in_a_tab_at_its_line`, `CV::TestTabs::test_a_second_file_gets_a_tab_and_switching_keeps_both` + written: `S::TestOpen::test_a_file_opened_again_keeps_its_tab` |
| TestOpen::test_file_that_cannot_be_read | b | `CV::TestTabs::test_a_file_that_cannot_be_read_is_reported` (a folder) + written (bytes that aren't text): `S::TestOpen::test_a_file_that_cannot_be_decoded` |
| TestOpen::test_new_file_opens_empty | b | written: `S::TestOpen::test_a_new_file_opens_empty` |
| TestOpen::test_preview_tab_is_replaced_by_the_next_one | a | `CV::TestPreviewTabsAndJumps::test_a_preview_tab_is_replaced_by_the_next_one_unless_edited_or_opened_for_real` |
| TestOpen::test_edited_or_opened_for_real_tabs_stay | a | same test |
| TestOpen::test_state_changes_are_reported | b | written: `S::TestOpen::test_state_changes_are_reported` |
| TestSave::test_edit_and_save | a | `CV::TestSaveAndClose::test_typing_marks_the_tab_and_ctrl_s_saves_it` (dirty mark, written, clean again); what was saved reaches the pages: `CV::TestSaveAndClose::test_saving_a_file_updates_the_pages` |
| TestSave::test_ctrl_s_saves | a | `CV::TestSaveAndClose::test_typing_marks_the_tab_and_ctrl_s_saves_it` |
| TestSave::test_save_all | b | written: `S::TestSave::test_save_all` |
| TestSave::test_overwriting_a_changed_file_asks | b | `CV::TestSaveAndClose::test_overwriting_a_file_changed_on_disk_asks` (cancel) + written (overwrite): `S::TestSave::test_overwriting_a_changed_file_asks_and_overwrites_if_told` |
| TestSave::test_save_error_is_reported | b | written: `S::TestSave::test_a_failed_save_is_reported` |
| TestSave::test_default_overwrite_question | a | the question goes through `app.asker`: `CV::TestSaveAndClose::test_overwriting_a_file_changed_on_disk_asks`, `S::TestSave::test_overwriting_a_changed_file_asks_and_overwrites_if_told` (the QMessageBox wiring is widget-only) |
| TestClose::test_closing_a_changed_tab_asks | b | `CV::TestSaveAndClose::test_closing_a_changed_tab_asks` (cancel, discard) + written (all three answers): `S::TestClose::test_closing_a_changed_tab_asks` |
| TestClose::test_close_button_of_the_tab | a | `CV::TestSaveAndClose::test_the_close_button_of_the_tab` |
| TestClose::test_close_all | b | written: `S::TestClose::test_close_all` |
| TestChangesOnDisk::test_tab_without_changes_follows_the_file | b | `CV::TestChangesOnDisk::test_a_tab_without_changes_follows_the_file` + written (the result, other files): `S::TestChangesOnDisk::test_what_is_reloaded_is_reported` |
| TestChangesOnDisk::test_tab_with_changes_shows_a_banner | b | `CV::TestChangesOnDisk::test_keep_my_version_keeps_the_changes` + written (saved without asking after): `S::TestChangesOnDisk::test_kept_changes_are_saved_without_asking` |
| TestChangesOnDisk::test_reload_from_disk_drops_the_changes | a | `CV::TestChangesOnDisk::test_a_tab_with_changes_shows_a_banner_and_reload_drops_them` |
| TestChangesOnDisk::test_deleted_file_closes_a_clean_tab | b | written: `S::TestChangesOnDisk::test_a_deleted_file_closes_a_clean_tab` (moves and deletes of the Files view: `CV::TestFileOperations`) |
| TestChangesOnDisk::test_deleted_file_with_changes_keeps_the_tab_and_says_so | b | written: `S::TestChangesOnDisk::test_a_deleted_file_with_changes_keeps_the_tab_and_says_so` |
| TestChangesOnDisk::test_reload_and_keep_of_unknown_files_do_nothing | b | written: `S::TestChangesOnDisk::test_reload_and_keep_of_files_that_are_not_open_do_nothing` |
| TestMarkersAndOptions::test_markers_reach_open_and_later_opened_files | b | written: `S::TestMarkersAndCompletion::test_markers_reach_open_and_later_opened_files` (from the page: `CV::TestSync::test_problems_of_the_page_are_marked_in_the_source`) |
| TestMarkersAndOptions::test_variables_for_the_completion | b | written: `S::TestMarkersAndCompletion::test_the_variables_of_the_completion_are_those_of_the_file` |
| TestMarkersAndOptions::test_options_apply_to_open_and_new_tabs | b | written: `V::TestOptions::test_wrapping_and_whitespace_apply_to_open_and_new_tabs` |
| TestMarkersAndOptions::test_find_bar_searches_the_current_tab | b | written: `code/find_and_gutter_test.py::test_the_marks_of_the_matches_go_with_the_find_bar` (Esc takes the marks away); Ctrl+F, typing, Enter: `CV::TestFindBar::test_ctrl_f_opens_the_bar_with_the_focus_and_enter_finds` |
| TestMarkersAndOptions::test_status_line | b | `CV::TestTabs::test_a_file_opens_in_a_tab_at_its_line` (Ln/Col) + written: `S::TestStatusLine::test_place_language_and_problems` |
| TestFindBar::test_replace | b | `CV::TestFindBar::test_replace_all`, `CV::TestFindBar::test_an_invalid_regex_says_so` + written (the status): `S::TestFindBar::test_replace_all_says_how_many_and_an_invalid_expression_says_so` |
| TestFindBar::test_search_without_an_editor | b | written: `S::TestFindBar::test_without_an_open_file_nothing_happens` |
| TestFindBar::test_selected_text_becomes_the_search | b | written: `S::TestFindBar::test_a_selected_word_becomes_the_search` |
| TestCodeView::test_modes_show_the_views | b | `CV::TestModes::test_the_modes_build_what_they_show_and_are_remembered` + written (`show_source`): `S::TestModes::test_showing_the_source_keeps_a_mode_that_shows_it` |
| TestCodeView::test_mode_and_layout_are_remembered | b | written: `V::TestOptions::test_mode_and_layout_are_remembered` |
| TestCodeView::test_unknown_stored_mode_falls_back | b | written: `V::TestOptions::test_an_unknown_stored_mode_falls_back_to_rendered` |
| TestCodeView::test_zoom_reset_with_an_open_file | b | written: `V::TestOptions::test_zoom_and_its_reset` |
| TestEditorFeatures::test_rename_id_asks_for_the_new_id | b | written: `S::TestRenameId::test_the_new_id_is_asked_for` |
| TestEditorFeatures::test_rename_cancelled_or_not_possible | b | written: `S::TestRenameId::test_cancelled_or_not_possible` |
| TestEditorFeatures::test_the_input_dialog | b | written: `S::TestRenameId::test_the_question_of_the_new_id` |
| TestEditorFeatures::test_ctrl_click_opens_the_referenced_file | b | written: `S::TestReferences::test_ctrl_click_opens_the_referenced_file` |
| TestEditorFeatures::test_ctrl_click_on_an_include_opens_the_part | b | written: `S::TestReferences::test_ctrl_click_on_an_include_opens_the_part` |
| TestEditorFeatures::test_hidden_folders_are_not_searched_for_links | b | written: `S::TestReferences::test_hidden_folders_are_not_searched_for_links` |
| TestEditorFeatures::test_the_object_at_the_cursor_is_reported_when_the_user_moves | b | moved by the user: `CV::TestSync::test_the_object_of_the_cursor_is_selected_in_the_preview`; written (moved by the app): `S::TestObjectAtCursor::test_moved_by_the_app_selects_nothing` |

stays: none (every test of these files runs through the widget `CodeEditor` or `SourceEditorWidget`).

## The code editor in the window (C2)

Quick paths relative to `tests/gui/quick/` where not given in full.
### tests/gui/source_editor_window_test.py

New Quick test files: `tests/gui/quick/code/window_links_test.py`, `unused_hints_test.py`, `rendered_view_test.py`,
`navigation_test.py`, `code_window_test.py`, and `tests/gui/quick/flows/code_parts_test.py`.

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestNavigationHistory::test_back_and_forward_buttons_follow_the_jumps | b | written: `code/window_links_test.py::TestUsagesOfAKey::test_a_single_usage_is_opened_and_back_returns_from_it` (jump from a usage, mouse back/forward); also `code/code_view_test.py::TestPreviewTabsAndJumps::test_the_back_and_forward_buttons_of_the_mouse_follow_the_jumps` |
| TestNavigationHistory::test_nothing_happens_without_history | b | written: `code/navigation_test.py::test_nothing_happens_without_history` |
| TestNavigationHistory::test_previews_and_restored_tabs_are_no_jumps | b | written: `code/navigation_test.py::test_previews_and_restored_tabs_are_no_jumps` |
| TestUsagesOfVariables::test_ctrl_click_on_a_key_without_usages_says_so | b | written: `code/window_links_test.py::TestUsagesOfAKey::test_a_key_without_usages_says_so` (real Ctrl+click, status line) |
| TestUsagesOfVariables::test_a_single_usage_is_opened | b | written: `code/window_links_test.py::TestUsagesOfAKey::test_a_single_usage_is_opened_and_back_returns_from_it` |
| TestUsagesOfVariables::test_several_usages_are_listed_to_choose_from | b | written: `code/window_links_test.py::TestUsagesOfAKey::test_several_usages_are_listed_and_one_is_chosen_by_activating_it` (usages of the analysis; the `code_view_test` ones stub them) |
| TestUsagesOfVariables::test_a_key_is_ctrl_clickable_in_a_variable_file | b | written: `code/window_links_test.py::TestKeysOfAVariableFile::test_a_key_is_ctrl_clickable_in_a_variable_file` |
| TestUnusedVariables::test_unused_variables_are_dimmed_and_explained | b | written: `code/unused_hints_test.py::test_unused_variables_are_dimmed_and_explained` (fixed: the hover card called the hint a warning) |
| TestUnusedVariables::test_the_hints_are_hidden_while_the_text_differs_from_the_analyzed_one | b | written: `code/unused_hints_test.py::test_the_hints_are_hidden_while_the_text_differs_from_the_analyzed_one` (Enter/Backspace) |
| TestOpening::test_double_click_in_the_tree_opens_the_file_next_to_the_rendered_view | b | written: `code/navigation_test.py::test_a_double_click_in_the_files_tree_opens_the_file_next_to_the_rendered_view` |
| TestOpening::test_the_rendered_view_shows_the_objects_of_the_open_file | a | `code/code_view_test.py::TestModes::test_the_rendered_view_shows_the_objects_of_the_open_file_and_marks_the_selected_one` |
| TestOpening::test_the_rendered_view_follows_the_current_tab | b | written: `code/rendered_view_test.py::test_the_rendered_view_follows_the_current_tab` (empty, placeholder) |
| TestOpening::test_the_rendered_view_says_when_it_is_out_of_date | b | `code/code_view_test.py::TestModes::test_the_rendered_view_says_when_it_is_out_of_date` + written: `code/rendered_view_test.py::test_the_rendered_view_is_up_to_date_again_after_saving` |
| TestOpening::test_selecting_an_object_shows_its_line | a | `code/code_view_test.py::TestSync::test_selecting_an_object_shows_its_line` (line + flash) |
| TestOpening::test_selecting_an_object_highlights_its_lines_in_the_rendered_jsonl | a | `properties/page_jsonl_test.py::TestPageJsonl::test_selecting_an_object_marks_its_line_and_dims_the_other_files` (lines, cleared on deselect); `flows/tabs_and_selection_test.py::test_a_selected_object_shows_in_every_part` |
| TestOpening::test_nothing_opens_while_the_source_is_hidden_or_the_draft_has_changes | a | `flows/tabs_and_selection_test.py::test_a_selection_opens_no_file_while_the_code_is_rendered_only_or_the_draft_has_changes` |
| TestOpening::test_ctrl_click_on_a_variable_opens_its_definition | b | written: `code/window_links_test.py::TestDefinitions::test_ctrl_click_on_a_variable_opens_its_definition` |
| TestOpening::test_files_that_cannot_be_opened_are_reported | b | written: `code/code_window_test.py::TestOpening::test_a_file_that_is_no_text_is_reported` (`code_view_test` tries a folder only) |
| TestSaving::test_saving_a_file_updates_the_pages | a | `code/code_view_test.py::TestSaveAndClose::test_saving_a_file_updates_the_pages` + `::test_typing_marks_the_tab_and_ctrl_s_saves_it` |
| TestSaving::test_saving_the_draft_updates_its_open_files | a | `flows/save_revert_deploy_test.py::test_save_writes_the_file_and_every_part_and_the_state_file_follow` (buffer == file) |
| TestSaving::test_the_own_save_is_no_change_on_disk | b | written: `code/code_window_test.py::TestDisk::test_the_own_save_is_no_change_on_disk` (watcher on) |
| TestSaving::test_saving_with_a_changed_draft_offers_the_reload_banner | a | `code/code_view_test.py::TestSaveWithADraft::test_saving_with_a_changed_draft_offers_the_reload_banner` |
| TestPartMode::test_the_files_tree_opens_a_part_tab_and_saving_writes_the_part | b | written: `flows/code_parts_test.py::test_the_files_tree_opens_a_part_tab_and_saving_writes_the_part` |
| TestPartAlone::test_the_text_editor_shows_a_part_on_its_own_and_saving_writes_only_the_part | b | written: `flows/code_parts_test.py::test_the_text_editor_shows_a_part_on_its_own_and_saving_writes_only_the_part` |
| TestPartAlone::test_done_with_changes_can_be_cancelled | b | written: same test (Done + Cancel keeps the tab and "card.jsonl (part)" dirty; Discard closes) |
| TestPartAlone::test_a_part_on_its_own_follows_a_change_on_disk | a | `flows/disk_and_files_test.py::test_a_part_on_its_own_follows_a_change_on_disk` |
| TestPartAlone::test_a_page_file_is_not_shown_as_a_part | b | written: `flows/code_parts_test.py::test_a_page_file_is_not_shown_as_a_part` |
| TestChangesOnDisk::test_an_open_file_follows_changes_made_elsewhere | b | written: `code/code_window_test.py::TestDisk::test_an_open_file_follows_changes_made_elsewhere` (through the watcher; `code_view_test` calls `external_changes` itself) |
| TestChangesOnDisk::test_changes_made_elsewhere_to_a_file_with_text_changes_conflict | b | written: `code/code_window_test.py::TestDisk::test_changes_made_elsewhere_to_a_file_with_text_changes_conflict` (+ `conflict` in the state file) |
| TestMarkersAndCompletion::test_problems_of_the_page_are_marked_in_the_source | b | written: `code/code_window_test.py::TestMarkers::test_problems_of_the_page_are_marked_at_their_line` (`code_view_test` checks only that some gutter row has a severity) |
| TestMarkersAndCompletion::test_errors_of_the_directives_are_marked_where_they_are | b | written: `code/code_window_test.py::TestMarkers::test_errors_of_the_directives_are_marked_where_they_are` |
| TestMarkersAndCompletion::test_the_page_editor_can_show_a_file_at_a_line | a | `shell_test.py::TestShell::test_reveal_opens_the_code_view_at_the_line`; `flows/save_revert_deploy_test.py::test_the_problems_of_a_deployment_show_in_devices_and_open_the_code_at_their_line` (cursor at the line) |
| TestMarkersAndCompletion::test_variables_of_the_files_of_the_device_are_offered | b | written: `code/code_window_test.py::TestCompletion::test_the_variables_of_the_files_of_the_device_are_offered` (+ typed `{{ ` and Ctrl+Space) |
| TestSessionAndState::test_open_files_are_remembered | b | written: `code/code_window_test.py::TestSessionAndState::test_open_files_are_remembered_and_opened_again_if_they_still_exist` |
| TestSessionAndState::test_the_state_describes_the_text_editor | b | written: `code/code_window_test.py::TestSessionAndState::test_the_state_file_describes_the_text_editor` (dirty, in the written file) |
| TestSessionAndState::test_closing_the_window_asks_about_unsaved_text | a | `flows/keys_close_restart_test.py::test_closing_the_window_asks_about_the_draft_and_the_text` |
| TestCursorSelectsObject::test_the_object_of_the_cursor_is_selected_in_the_preview | a | `code/code_view_test.py::TestSync::test_the_object_of_the_cursor_is_selected_in_the_preview` |
| TestCursorSelectsObject::test_it_does_not_jump_back_to_the_first_line_of_the_object | a | `flows/tabs_and_selection_test.py::test_a_selection_of_the_object_at_the_cursor_keeps_the_cursor_where_it_is` |
| TestCursorSelectsObject::test_nothing_happens_for_text_that_differs_from_the_draft_or_without_object | b | `flows/tabs_and_selection_test.py::test_the_cursor_selects_nothing_in_a_text_that_differs_from_the_draft` + written: `code/code_window_test.py::TestCursor::test_the_cursor_selects_nothing_outside_of_an_object_or_in_a_file_without_objects` |
| TestCursorSelectsObject::test_an_object_on_another_page_switches_the_page | a | `flows/tabs_and_selection_test.py::test_the_cursor_in_the_code_selects_its_object` (page 1 to 2) |
| TestMistakesDoNotCrash::test_a_template_that_uses_a_renamed_object_is_kept_as_written | b | written: `code/code_window_test.py::TestMistakesDoNotCrash::test_a_template_that_uses_a_renamed_object_is_kept_as_written` |
| TestUsagesPopup::test_selecting_a_usage_shows_the_code_around_it | b | written: `code/window_links_test.py::TestUsagesOfAKey::test_several_usages_are_listed_and_one_is_chosen_by_activating_it` (the preview follows Down) |
| TestUsagesPopup::test_a_usage_is_chosen_by_activating_it_not_by_selecting_it | b | written: same test (Down opens nothing, Return opens) |
| TestUsagesPopup::test_many_usages_do_not_make_the_popup_bigger_than_the_screen | b | written: `code/window_links_test.py::TestUsagesOfAKey::test_many_usages_do_not_make_the_card_bigger_than_the_window` |
| TestUsagesPopup::test_activating_a_file_folds_it | b | written: `code/window_links_test.py::TestUsagesOfAKey::test_a_click_on_a_file_folds_its_usages` (fixed: Quick had no folding) |
| TestUsagesPopupColors::test_text_that_can_not_be_read_on_the_mark_gets_a_readable_color | d | `readable_on`/`contrast` live in `gui/qtcore/usage_markup.py` (Quick uses them); `usages_popup.py` only re-exports `_readable_on`: move the test with an import from `usage_markup` |

stays: none (every test of the file uses the widget window or `usages_popup`).

## The window, tabs, tool windows, disk changes, plates (D1)

Quick paths are relative to `tests/gui/quick/`.

### tests/gui/main_window_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestSelectedDeviceIsRemembered::test_the_device_of_the_last_session_is_selected_again | b | written: shared/last_session_test.py::TestSelectedDeviceIsRemembered::test_the_device_of_the_last_session_is_selected_again (+ ::test_the_device_of_a_session_without_tabs_is_selected_again) |
| TestSelectedDeviceIsRemembered::test_nothing_is_selected_for_another_config_directory | b | written: shared/last_session_test.py::TestSelectedDeviceIsRemembered::test_nothing_is_selected_for_another_config_directory |
| TestSelectedDeviceIsRemembered::test_a_device_that_is_gone_is_not_selected | b | written: shared/last_session_test.py::TestSelectedDeviceIsRemembered::test_a_device_that_is_gone_is_not_selected |
| TestLogsPanel::test_is_hidden_and_not_connected_until_it_is_shown | a | devices/logs_test.py::TestLogs::test_not_connected_until_the_view_opens |
| TestLogsPanel::test_connects_only_while_it_is_visible | a | devices/logs_test.py::TestLogs::test_not_connected_until_the_view_opens (opened: connected; closed: inactive) |
| TestEnableLogColors::test_enables_the_colors_at_the_plate_and_in_config_json | b | devices/logs_test.py::TestEnableColors::(same name) didn't check that the write is the app's own; written: devices/log_colors_test.py::test_the_config_json_written_with_the_colors_is_no_change_on_disk |
| TestEnableLogColors::test_enables_the_colors_at_the_plate_only | a | devices/logs_test.py::TestEnableColors::test_enables_the_colors_at_the_plate_only |
| TestEnableLogColors::test_a_config_without_the_setting_is_reported_and_nothing_is_sent | a | devices/logs_test.py::TestEnableColors::(same name) |

### tests/gui/device_tabs_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestDeviceTabs::test_opening_a_second_device_keeps_the_first_tab_with_its_page_and_zoom | a | shared/tabs_test.py::TestDeviceTabs::test_opening_a_second_device_keeps_the_first_tab_with_its_page; zoom per tab: preview/part_test.py::test_each_tab_keeps_its_zoom_and_a_closed_tab_its_view_goes |
| TestDeviceTabs::test_switching_back_does_not_load_the_device_again | a | shared/tabs_test.py::TestDeviceTabs::(same name); flows/tabs_and_selection_test.py::test_devices_open_tabs_and_the_views_follow_the_active_one |
| TestDeviceTabs::test_the_panels_follow_the_active_tab | a | shared/tabs_test.py::TestDeviceTabs::test_the_plates_and_the_session_follow_the_active_tab; flows/tabs_and_selection_test.py::test_each_tab_keeps_its_mode_and_selection_and_the_views_follow_the_switch; the state file part written: state_file_contents_test.py::test_the_device_follows_the_active_tab |
| TestDeviceTabs::test_a_closed_tab_keeps_its_draft | a | shared/tabs_test.py::TestDeviceTabs::test_a_closed_tab_keeps_its_draft |
| TestDeviceTabs::test_closing_the_last_tab_shows_that_no_device_is_selected | a | shared/tabs_test.py::TestDeviceTabs::test_closing_the_last_tab_leaves_the_spare_editor_and_asks_to_select_a_device |
| TestDeviceTabs::test_the_title_of_a_tab_marks_unsaved_changes | a | shared/tabs_test.py::TestDeviceTabs::test_the_title_of_a_tab_marks_unsaved_changes; the mark goes after Save from another tab: draft_actions_test.py::TestSave::test_save_writes_the_changes_of_every_tab_after_listing_the_files_the_tab_doesnt_show |
| TestDeviceTabs::test_undo_undoes_in_the_draft_of_the_active_tab | b | written: flows/tabs_parity_test.py::test_ctrl_z_undoes_in_the_draft_of_the_active_tab |
| TestUndoPerFile::test_undo_of_an_edit_of_several_files_is_refused_in_a_tab_that_does_not_show_all_newer_changes | a | shared/tabs_test.py::TestUndoPerFile::(same name) |
| TestDeviceLogs::test_the_log_of_a_device_survives_a_tab_switch | a | devices/logs_test.py::TestLogs::test_the_log_of_a_device_survives_a_tab_switch_and_goes_with_its_tab |
| TestDeviceLogs::test_closing_a_tab_drops_its_log | a | devices/logs_test.py::TestLogs::test_the_log_of_a_device_survives_a_tab_switch_and_goes_with_its_tab |
| TestDeviceLogs::test_every_open_device_streams_while_the_dock_is_open | a | devices/logs_test.py::TestLogs::test_every_open_device_streams_while_the_view_is_open (the widget's "another dock of its group raised over it" doesn't exist in Quick: a place shows one view at a time, AGENTS.md "Views (docks) and tool window rails") |

### tests/gui/part_tabs_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestPartTabs::test_edit_the_part_opens_a_part_tab_which_is_focused_when_asked_for_again | a | shared/part_tabs_test.py::TestPartTabs::(same name); Done clicked: flows/parts_test.py::test_edit_the_part_from_the_properties |
| TestPartTabs::test_the_same_part_on_two_devices_and_an_edit_of_it_in_both | a | shared/part_tabs_test.py::TestPartTabs::(same name) |
| TestPartTabs::test_undo_and_the_mark_of_unsaved_changes_are_about_the_part_and_its_file | a | shared/part_tabs_test.py::TestPartTabs::(same name) |
| TestPartTabs::test_a_part_that_no_page_includes_is_a_part_tab_of_its_own | a | shared/part_tabs_test.py::TestPartTabs::(same name); through the Files menu: flows/disk_and_files_test.py::test_a_part_on_its_own_follows_a_change_on_disk |
| TestPartTabs::test_a_revert_goes_on_in_the_instance_and_a_part_that_is_not_included_anymore_closes_its_tab | a | shared/part_tabs_test.py::TestPartTabs::(same name) |
| TestPartTabs::test_live_preview_of_the_device_sends_the_page_of_the_tab_that_was_active_last | a | shared/part_tabs_test.py::TestPartTabs::(same name) |
| TestPartTabs::test_the_bar_of_a_part_tab_stays_one_line_in_a_small_window | b | written: flows/tabs_parity_test.py::test_the_bar_of_a_part_tab_stays_one_line_in_a_small_window (failed before the fix: Done cut off at the right; fixed in PartModeBar.qml) |
| TestSaveAll::test_save_writes_the_changes_of_every_tab_after_listing_the_files_the_tab_doesnt_show | a | draft_actions_test.py::TestSave::(same name) |
| TestSaveAll::test_save_in_a_part_tab_writes_the_other_files_of_the_device_too | a | draft_actions_test.py::TestSave::(same name) |
| TestSaveAll::test_a_part_on_its_own_is_saved_by_its_tab_alone_also_when_it_is_closed_in_the_background | a | draft_actions_test.py::TestSave::(same name) |
| TestTabsInTheStateFile::test_the_state_lists_the_tabs_with_an_image_of_each_device | b | written: state_file_contents_test.py::test_the_state_lists_the_tabs_with_an_image_of_each_device |
| TestTabsInTheStateFile::test_the_state_lists_the_devices_sorted | b | written: state_file_contents_test.py::test_the_state_lists_the_devices_sorted |
| TestTabsInTheStateFile::test_images_of_an_earlier_run_are_removed_on_start | b | written: state_file_contents_test.py::test_images_of_an_earlier_run_are_removed_on_start |
| TestTabsOfTheLastSession::test_the_tabs_and_the_active_one_are_opened_again_without_live_preview | a | shared/part_tabs_test.py::TestTabsOfTheLastSession::(same name) |
| TestTabsOfTheLastSession::test_tabs_of_a_device_or_part_that_is_gone_are_skipped | a | shared/part_tabs_test.py::TestTabsOfTheLastSession::(same name) |

### tests/gui/tool_window_rails_test.py

stays (Qt-free, `gui/domain/tool_window_rails.py`): TestLayout::test_the_places_of_the_rails, test_a_click_opens_a_closed_view_and_closes_an_open_one, test_the_first_half_of_a_rail_is_its_first_group, test_one_open_view_per_place, test_opening_a_view_closes_the_open_one_of_its_place, test_a_place_has_a_size_of_its_own_or_the_default_of_its_side, test_a_view_moves_to_another_place_and_within_its_place, test_the_arrangement_survives_the_settings, test_the_remembered_order_of_a_place, test_a_broken_setting_is_ignored, test_reset_and_normalize.

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestLayout::* (the 11 tests above) | stays | Qt-free model |
| TestToolWindowRails::test_a_button_per_view_in_the_group_of_its_place | a | tool_windows_test.py::test_the_views_start_in_their_places |
| TestToolWindowRails::test_views_of_two_places_are_open_together_and_one_per_place | a | tool_windows_test.py::test_a_click_opens_a_view_and_closes_the_other_one_of_its_place; tool_windows_test.py::test_the_view_menu_opens_views_hides_the_rails_and_restores_the_layout |
| TestToolWindowRails::test_a_view_moves_to_another_place | a | tool_windows_test.py::test_a_view_moves_with_its_menu; a place's size: tool_windows_test.py::test_the_arrangement_and_the_sizes_are_remembered |
| TestToolWindowRails::test_a_button_is_dragged_to_another_rail_and_back | a | tool_windows_test.py::test_a_button_is_dragged_to_another_rail_and_back |
| TestToolWindowRails::test_the_arrangement_is_remembered | a | tool_windows_test.py::test_the_arrangement_and_the_sizes_are_remembered |
| TestToolWindowRails::test_a_dock_added_later_gets_a_button | b | written: tool_windows_parity_test.py::test_a_view_the_remembered_arrangement_does_not_know_gets_its_place_and_a_button (Quick views are `ToolView`s with a slot, so "later" means a view the remembered arrangement doesn't know) |
| TestToolWindowRails::test_a_floating_view_keeps_its_place_open | c | Quick has no floating tool windows. They are deferred, not dropped: docs/qt-quick-phase-1b.md, "Risks" ("Floating windows are Phase 5"); docs/qt-quick-migration.md, Spike 3 ("Not done: a floating window"). Needs a Quick test when Phase 5 adds them (TODO.md entry added). |
| TestToolWindowRails::test_the_rails_can_be_hidden | a | tool_windows_test.py::test_the_view_menu_opens_views_hides_the_rails_and_restores_the_layout |

### tests/gui/disk_changes_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestChangesOnDisk::test_a_draft_without_changes_follows_the_files | a | shared/disk_changes_test.py::TestChangesOnDisk::test_a_draft_without_changes_follows_the_files_on_the_same_page; flows/disk_and_files_test.py::test_a_clean_draft_reloads_quietly_on_the_same_page |
| TestChangesOnDisk::test_a_draft_with_changes_is_kept_and_a_banner_offers_to_reload | a | shared/disk_changes_test.py::TestChangesOnDisk::(same name); flows/disk_and_files_test.py::test_a_dirty_draft_shows_the_banner_and_reload_takes_the_files |
| TestChangesOnDisk::test_changes_of_another_device_do_not_affect_a_draft | a | shared/disk_changes_test.py::TestChangesOnDisk::(same name) |
| TestChangesOnDisk::test_saving_is_not_a_change_by_someone_else | a | shared/disk_changes_test.py::TestChangesOnDisk::test_what_the_app_wrote_is_not_a_change_by_someone_else; draft_actions_test.py::TestSave::test_saved_edits_can_be_undone_and_the_files_are_no_change_on_disk |
| TestChangesOnDisk::test_saved_edits_can_be_undone | a | draft_actions_test.py::TestSave::test_saved_edits_can_be_undone_and_the_files_are_no_change_on_disk |
| TestChangesOnDisk::test_a_change_on_disk_after_saving_starts_a_new_history | a | flows/disk_and_files_test.py::test_a_change_on_disk_after_saving_starts_a_new_history |
| TestChangesOnDisk::test_a_file_that_can_not_be_loaded_keeps_what_is_shown | a | shared/disk_changes_test.py::TestChangesOnDisk::(same name) |
| TestChangesOnDisk::test_pages_that_can_not_be_rendered_keep_what_is_shown | a | shared/disk_changes_test.py::TestChangesOnDisk::(same name) |
| TestChangesOnDisk::test_a_device_whose_pages_can_not_be_rendered_shows_why | a | shared/tabs_test.py::TestLoading::test_a_device_whose_pages_can_not_be_rendered_shows_why_and_retries |
| TestGuiStateFile::test_the_state_describes_what_is_open | b | written: state_file_contents_test.py::test_the_state_describes_what_is_open |
| TestGuiStateFile::test_the_state_reports_the_draft_and_changes_on_disk | b | written: state_file_contents_test.py::test_the_state_reports_the_draft_and_changes_on_disk |
| TestGuiStateFile::test_the_state_reports_why_a_file_can_not_be_loaded | b | written: state_file_contents_test.py::test_the_state_reports_why_a_file_can_not_be_loaded |
| TestGuiStateFile::test_the_state_has_an_image_of_the_preview_that_follows_changes_on_disk | b | written: state_file_contents_test.py::test_the_state_has_an_image_of_the_preview_that_follows_changes_on_disk (state_file_test.py fakes `render_png`) |
| TestGuiStateFile::test_the_state_says_when_the_gui_is_closed | b | written: state_file_contents_test.py::test_the_state_says_when_the_window_is_closed_and_the_image_goes (state_file_test.py checks `running` only, not that preview.png goes) |
| TestEditMode::test_the_properties_are_shown_only_in_edit_mode | a | shell_test.py::TestMenus::test_edit_mode_opens_the_properties_and_they_follow_the_active_tab |

### tests/gui/plates_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestConnections::test_both_devices_are_connected_at_once | a | shared/plates_test.py::TestConnections::test_both_devices_are_connected_at_once_and_the_status_follows_the_active_tab |
| TestConnections::test_closing_a_tab_closes_its_connection | a | shared/plates_test.py::TestConnections::test_closing_a_tab_closes_its_connection |
| TestLivePreviewPerDevice::test_live_preview_keeps_running_in_a_background_tab | a | shared/plates_test.py::TestLivePreviewPerDevice::(same name) |
| TestLivePreviewPerDevice::test_an_edit_of_a_shared_file_in_one_tab_is_sent_to_the_plate_of_the_other | a | shared/plates_test.py::TestLivePreviewPerDevice::(same name) |
| TestLivePreviewPerDevice::test_live_preview_is_refused_beyond_the_limit_and_names_the_others | a | shared/plates_test.py::TestLivePreviewPerDevice::(same name); flows/live_preview_test.py::test_live_preview_from_devices_and_refused_beyond_the_limit |
| TestDevicesPanel::test_a_row_per_device_with_its_plate | a | devices/devices_test.py::TestRows::test_a_row_per_device_with_its_plate; shared/plates_test.py::TestRows::test_a_row_per_device_with_its_plate |
| TestDevicesPanel::test_a_click_opens_or_focuses_the_tab_of_the_device | a | devices/devices_test.py::TestView::test_a_click_opens_or_focuses_the_tab_of_the_device |
| TestDevicesPanel::test_the_context_menu_closes_a_device_and_opens_its_config | a | devices/devices_test.py::TestView::test_the_context_menu_closes_a_device; devices/devices_test.py::TestMenu::test_entries_follow_the_device; devices/devices_test.py::TestMenu::test_open_config_json_and_reboot (through `shell.reveal`: shell_test.py::TestShell::test_reveal_opens_the_code_view_at_the_line) |

## Files, deploy, Live device, logs, qtcore (D2)

Quick paths below are relative to `tests/gui/quick/`.

### tests/gui/file_tree_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestScanFileTree::* (3) | stays | Qt-free (`gui/domain/file_tree.py`) |
| TestFormatPages::test_ranges | stays | Qt-free |
| TestRelativeConfigPath::test_relative_to_the_config_directory | stays | Qt-free |
| TestDefaultTargetComponent::* (5) | stays | Qt-free |
| TestUsedFiles::* (3) | stays | Qt-free |
| TestFileTreeWidget::test_files_show_their_pages_and_the_target | a | files/file_tree_rows_test.py::TestRows::test_files_show_their_pages_and_the_target |
| TestFileTreeWidget::test_a_long_second_column_does_not_shorten_the_names | b | written: files/file_row_layout_test.py::test_a_long_second_column_does_not_shorten_the_names (FileRow width sharing, wide and narrow) |
| TestFileTreeWidget::test_parts_the_preview_shows_are_used_and_not_dimmed | a | files/file_tree_rows_test.py::TestRows::test_parts_the_preview_shows_are_used_and_not_dimmed |
| TestFileTreeWidget::test_a_jsonl_file_that_is_no_page_file_can_be_edited_as_a_part | a | files/file_tree_rows_test.py::TestMenu::test_a_jsonl_file_that_is_no_page_file_can_be_edited_as_a_part (entries) + files/files_backend_test.py::TestMenu::test_a_file_that_is_no_page_file_can_be_edited_as_a_part (the action opens the part tab) |
| TestFileTreeWidget::test_a_part_that_only_unused_files_include_is_not_used | a | files/file_tree_rows_test.py::TestRows::test_a_part_that_only_unused_files_include_is_not_used |
| TestFileTreeWidget::test_files_the_plate_never_uses_are_hidden_unless_all_are_shown | a | files/file_tree_rows_test.py::TestRows::test_files_the_plate_never_uses_are_hidden_unless_all_are_shown |
| TestFileTreeWidget::test_a_used_variable_file_shows_what_is_used_and_is_not_dimmed | a | files/file_tree_rows_test.py::TestRows::test_a_used_variable_file_shows_what_is_used_and_is_not_dimmed |
| TestFileTreeWidget::test_show_all_is_remembered | a | files/files_backend_test.py::TestShown::test_show_all_is_remembered |
| TestFileTreeWidget::test_a_folder_without_used_files_is_hidden | a | files/file_tree_rows_test.py::TestRows::test_a_folder_without_used_files_is_hidden |
| TestFileTreeWidget::test_the_config_of_the_device_is_always_shown_as_its_settings | a | files/file_tree_rows_test.py::TestRows::test_the_config_of_the_device_is_always_shown_as_its_settings + files/files_backend_test.py::TestSelecting::test_opening_a_file_shows_it_in_the_code_view_and_a_folder_opens_and_closes (config.json opens) |
| TestFileTreeWidget::test_selecting_a_file_highlights_it_and_a_folder_ends_the_highlight | a | files/files_backend_test.py::TestSelecting::test_selecting_a_file_highlights_it_and_a_folder_ends_the_highlight |
| TestFileTreeWidget::test_double_click_opens_the_file_as_text | a | files/files_view_test.py::test_a_click_selects_and_highlights_a_double_click_opens + files/files_backend_test.py::TestSelecting::test_opening_a_file_shows_it_in_the_code_view_and_a_folder_opens_and_closes (a folder only opens/closes) |
| TestFileTreeWidget::test_reveal_selects_the_file_without_highlighting_it | a | files/files_backend_test.py::TestSelecting::test_selecting_an_object_selects_its_file_without_highlighting_it |
| TestTopLevelFolders::test_every_top_level_folder_says_what_it_is_for | a | files/file_tree_rows_test.py::TestRows::test_every_top_level_folder_says_what_it_is_for |
| TestLegend::test_the_legend_explains_the_colors_and_the_second_column | a | files/file_tree_rows_test.py::TestLegend::test_the_legend_explains_the_colors_and_the_second_column + files/files_view_test.py::test_the_tree_and_its_legend ("Second column" is QML text of FilesLegend) |

### tests/gui/file_actions_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestMenu::test_what_the_config_needs_cant_be_renamed_moved_or_deleted | a | files/files_backend_test.py::TestMenu::test_what_the_config_needs_cant_be_renamed_moved_or_deleted |
| TestOperations::test_a_rename_changes_the_run_line_and_the_editor_follows | a | files/files_backend_test.py::TestOperations::test_a_rename_changes_the_run_line_and_the_pages_follow + flows/disk_and_files_test.py::test_a_rename_in_files_changes_the_references_the_code_and_the_draft (open text tabs follow) |
| TestOperations::test_a_new_page_file_is_run_from_boot_cmd_and_opened | a | files/files_backend_test.py::TestOperations::test_a_new_page_file_is_run_from_boot_cmd_and_opened |
| TestOperations::test_nothing_changes_when_the_question_is_cancelled | a | files/files_backend_test.py::TestOperations::test_nothing_changes_when_the_question_is_cancelled |
| TestOperations::test_files_with_unsaved_changes_of_the_draft_are_not_changed | a | files/files_backend_test.py::TestOperations::test_files_with_unsaved_changes_of_the_draft_are_not_changed |
| TestOperations::test_a_refused_operation_says_why_and_opens_the_line_to_change | a | files/files_backend_test.py::TestOperations::test_a_refused_operation_says_why_and_opens_the_line_to_change |

### tests/gui/deploy_problems_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestDialog::test_shows_the_error_where_it_is_and_how_to_fix_it | b | written: devices/deploy_problems_parity_test.py::test_shows_the_error_where_it_is_and_how_to_fix_it (title, message as written, location, hint) |
| TestDialog::test_the_location_opens_the_file_at_the_line | a | devices/devices_test.py::TestDeployProblems::test_a_failed_deployment_shows_its_problems_and_opens_their_files |
| TestDeploy::test_files_that_cant_be_processed_open_the_dialog_and_nothing_is_uploaded | a | devices/devices_test.py::TestDeployProblems::test_a_failed_deployment_shows_its_problems_and_opens_their_files + flows/save_revert_deploy_test.py::test_the_problems_of_a_deployment_show_in_devices_and_open_the_code_at_their_line |
| TestDeploy::test_the_location_opens_the_file_in_the_text_editor | a | flows/save_revert_deploy_test.py::test_the_problems_of_a_deployment_show_in_devices_and_open_the_code_at_their_line |

### tests/gui/deploy_purge_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestDeployAndRemoveOtherFiles::test_lists_the_files_and_deletes_them_when_confirmed | a | draft_actions_test.py::TestDeploy::test_lists_the_files_and_deletes_them_when_confirmed |
| TestDeployAndRemoveOtherFiles::test_nothing_is_deployed_when_it_is_cancelled | a | draft_actions_test.py::TestDeploy::test_nothing_is_deployed_when_it_is_cancelled |
| TestDeployAndRemoveOtherFiles::test_without_other_files_it_deploys_without_asking | a | draft_actions_test.py::TestDeploy::test_without_other_files_it_deploys_without_asking |
| TestDeployAndRemoveOtherFiles::test_deploy_does_not_purge | a | draft_actions_test.py::TestDeploy::test_deploy_does_not_purge |
| TestDeployActions::test_are_disabled_while_the_editor_is_busy | a | draft_actions_test.py::TestDeploy::test_are_disabled_while_the_editor_is_busy; without asking the commands again by hand: deploy_while_busy_test.py::test_deploy_is_disabled_while_the_editor_is_busy |

### tests/gui/live_device_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestLiveDevice::test_shows_the_plate_and_refreshes_after_a_restore | a | devices/live_device_test.py::test_shows_the_plate_and_refreshes_after_a_restore (a hidden view pauses; "another view of its place closes it": tool_windows_test.py::test_a_click_opens_a_view_and_closes_the_other_one_of_its_place; in the View menu: tool_windows_test.py::test_the_view_menu_opens_views_hides_the_rails_and_restores_the_layout) |
| TestLiveDevice::test_controls_the_plate_of_the_active_tab | a | devices/live_device_test.py::test_controls_the_plate_of_the_active_tab + preview/view_test.py::test_the_plate_is_darkened_like_its_screen |

### tests/gui/log_view_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestLogView::test_shows_the_lines_of_the_entries | a | devices/logs_test.py::TestLines::test_a_line_in_its_parts + TestLogs::test_the_filter_hides_other_lines_and_brings_them_back (texts) |
| TestLogView::test_the_level_gives_the_message_its_color | b | written: devices/logs_parity_test.py::test_the_level_gives_the_message_its_color (error guessed without ANSI; logs_test screenshot test only checked debug/warning) |
| TestLogView::test_the_filter_hides_other_entries_and_brings_them_back | a | devices/logs_test.py::TestLogs::test_the_filter_hides_other_lines_and_brings_them_back |
| TestLogView::test_clear | a | devices/logs_test.py::TestLogs::test_clear_and_follow_are_commands_of_the_header |
| TestLogView::test_follows_the_newest_entry_but_not_after_scrolling_up | a | devices/logs_test.py::TestView::test_follows_the_newest_line_but_not_after_scrolling_up |
| TestLogView::test_the_hint_for_missing_colors_asks_to_enable_them | b | written: devices/logs_parity_test.py::test_the_note_for_missing_colors_asks_to_enable_them |
| TestLogView::test_a_button_follows_the_log_again_after_scrolling_up | a | devices/logs_test.py::TestView::test_follows_the_newest_line_but_not_after_scrolling_up (button shows, new lines don't move it, click follows); following new lines after that: devices/logs_parity_test.py::test_scrolling_back_to_the_end_by_hand_follows_again |
| TestLogView::test_scrolling_back_to_the_end_by_hand_hides_the_button | b | written: devices/logs_parity_test.py::test_scrolling_back_to_the_end_by_hand_follows_again |
| TestLogView::test_the_status_line | b | written: devices/logs_parity_test.py::test_a_lost_connection_shows_why_as_an_error (pill "Reconnecting…", tone bad, error in the text) |
| TestLogStreamController::* (7) | stays | `gui/qtcore/log_stream.py` |

### tests/gui/garbage_collection_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestMainThreadGarbageCollector::test_widgets_in_cycles_are_deleted_in_the_main_thread | stays | `gui/qtcore/garbage_collection.py` (a plain QWidget as the object, no gui/qt) |

### tests/gui/throttle_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestLatestValueThrottle::* (4) | stays | `gui/qtcore/throttle.py` |

### tests/gui/config_watcher_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestConfigWatcher::* (6) | stays | `gui/qtcore/config_watcher.py` |

### tests/gui/ui_session_store_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestUiSessionStore::* (5) | stays | `gui/qtcore/ui_session_store.py` |

### tests/gui/connection_test.py

| Test | Verdict | Quick test / reason |
|---|---|---|
| TestConnectionStatus::* (9) | stays | Qt-free, `gui/domain/connection.py` |
