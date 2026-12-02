# Implementation Plan: Person picker search and sort

## Overview

Add a shared Swedish sort helper, then convert the three picker groups, one top-level task each, and finish with verification. Shell output is often swallowed, so test runs write their results to files that are read back.

## Tasks

- [x] 1. Event editor participant picker
  - [x] 1.1 Add `sort_by_display_text` helper to `slaktbusken/ui/widgets/search_combo_box.py`
    - Sort by `swedish_sort_key` of the text, with id as tiebreak
    - _Requirements: 1.2, 2.2, 3.1_
  - [x] 1.2 Swap `participant_person_combo` for a `SearchComboBox` in `EventEditor.__init__`
    - Replace the widget in `participant_edit_layout` before `_populate_combos`; leave `ui_event_editor.py` unedited
    - Copy size policy and tooltip; keep the attribute name
    - _Requirements: 1.1, 1.6_
  - [x] 1.3 Sort rows in `_refresh_participant_person_combo()`
    - Keep the empty first item, `_LifeYearIndex`, plausible-parent filter, `_participant_combo_rows` cache (sorted order), `currentData()` in `_on_add_participant`, and reset to index 0
    - _Requirements: 1.2, 1.3, 1.4, 1.5_
  - [x] 1.4 Update and add tests
    - Update `_expected_rows` in `tests/test_ui/test_event_editor_performance.py` to sorted order
    - Check `test_event_editor_participant_picker.py` and `test_event_editor_placement_roles.py`
    - Add tests for å/ä/ö order, substring search, selection and add-then-reset
    - Add Property 1 and Property 2 as Hypothesis tests for the helper and `matching_indexes`
    - **Property 1: Pickers list entries in Swedish order**
    - **Property 2: Substring search finds every containing entry**
    - **Validates: Requirements 1.1–1.6**

- [x] 2. DNA editor Profil 1/2 pickers
  - [x] 2.1 Replace `match_profile1_combo` and `match_profile2_combo` with `SearchComboBox`
    - Use `_replace_form_field` in `DnaEditor.__init__` before the first refill
    - _Requirements: 2.1_
  - [x] 2.2 Fill the pickers with sorted Profile_Labels in `_refresh_profile_combos()`
    - Reuse `_profile_display_label` from `dna_match_dialog.py` (move to a neutral module if the import is circular)
    - Keep the placeholder item, `profile.id` as data and the restored selection
    - _Requirements: 2.2, 2.3, 2.6_
  - [x] 2.3 Add tests
    - "charlott" finds Ann-Charlotte and Charlotte; "anders" finds Per-Anders and Andersson
    - Selection returns the profile id; "Synligt Namn" still in `test_dna_editor_profile_person_fix.py`
    - Add Property 3 as a Hypothesis test of the label
    - **Property 3: Profile label holds person name and kit**
    - **Validates: Requirements 2.1–2.6**

- [x] 3. Swedish sort for existing type-to-search fields
  - [x] 3.1 Sort in `PersonSearchWidget.set_persons()`
    - Verify callers in `dna_editor.py` and `ui/merge/candidate_section.py`, and that `SlotSearchControl` still works
    - _Requirements: 3.1, 3.2_
  - [x] 3.2 Sort in `person_editor.py` `_populate_parent_person_combo()`
    - Keep the `QCompleter` with `MatchContains`
    - _Requirements: 3.3_
  - [x] 3.3 Sort in `person_list_widget.py` `_populate_person_combo()`
    - Keep the completer and the `events_by_participant` labels
    - _Requirements: 3.4_
  - [x] 3.4 Add tests
    - Order with å/ä/ö, substring search and selection for each of the three fields
    - Extend the Property 1 test to `PersonSearchWidget`, the parent combo and the person list combo
    - **Property 1: Pickers list entries in Swedish order**
    - **Validates: Requirements 3.1–3.4**

- [x] 4. Final verification
  - Run `$env:QT_QPA_PLATFORM='offscreen'; $env:PYTHONIOENCODING='utf-8'; python -m pytest tests/test_ui -q -p no:cacheprovider *> ui_tests.txt` and read the file back
  - Run `python scripts/run_mandatory_tests.py *> mandatory_tests.txt` and read the file back
  - Fix failures without editing or weakening any Dataskydd test; delete the output files afterwards
  - _Requirements: 4.1, 4.2, 4.3_

## Notes

- No commits are part of this plan.
- Each task references the requirements it satisfies.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2.1", "3.1", "3.2", "3.3"] },
    { "id": 2, "tasks": ["1.3", "2.2"] },
    { "id": 3, "tasks": ["1.4", "2.3", "3.4"] }
  ]
}
```
