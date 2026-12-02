# Requirements Document

## Introduction

Person selection lists in Släktbusken must be sorted in Swedish alphabetical order and be searchable by typing, with a substring match. The work reuses the existing `SearchComboBox` widget and the existing `swedish_sort_key` function. It covers the event editor participant picker, the Profil 1/2 pickers on the DNA editor Matchningar tab, and the existing type-to-search person fields.

## Glossary

- **SearchComboBox**: The editable combo box in `slaktbusken/ui/widgets/search_combo_box.py` that filters its entries by case-insensitive substring while the user types.
- **Swedish_Order**: Ordering by `swedish_sort_key` (case-insensitive, å, ä, ö after z), with the person id as tiebreak.
- **Event_Editor**: The `EventEditor` class in `slaktbusken/ui/editors/event_editor.py`.
- **Participant_Picker**: The person combo box in the Event_Editor used to add a participant to an event.
- **DNA_Editor**: The `DnaEditor` class in `slaktbusken/ui/editors/dna_editor.py`.
- **Profile_Picker**: Either of the `match_profile1_combo` and `match_profile2_combo` combo boxes on the Matchningar tab of the DNA_Editor.
- **Profile_Label**: The text "Person Name — kit (Company, type)" shown for one DNA profile, as built by `_profile_display_label`.
- **Person_Search_Widget**: `PersonSearchWidget` in `slaktbusken/ui/widgets/person_search_widget.py`, including its subclass `SlotSearchControl`.
- **Parent_Person_Combo**: The parent person picker of `person_editor.py`, filled by `_populate_parent_person_combo`.
- **Person_List_Picker**: The person combo of `person_list_widget.py`, filled by `_populate_person_combo`.

## Requirements

### Requirement 1: Event editor participant search

**User Story:** As a researcher, I want to find a participant by typing part of the name, so that I can add people to an event without scrolling a long list.

#### Acceptance Criteria

1. THE Event_Editor SHALL present the Participant_Picker as a SearchComboBox.
2. WHEN the Participant_Picker is filled, THE Event_Editor SHALL list the persons in Swedish_Order after the empty first item.
3. WHEN the user types text into the Participant_Picker, THE Participant_Picker SHALL offer every person whose displayed text contains the typed text, ignoring case.
4. WHEN the Participant_Picker is filled, THE Event_Editor SHALL omit persons that the plausible-parent filter excludes.
5. WHEN a participant has been added, THE Event_Editor SHALL reset the Participant_Picker to the empty first item.
6. WHEN the user confirms a choice with Enter, THE Participant_Picker SHALL keep the choice and leave the editor dialog open.

### Requirement 2: DNA profile search

**User Story:** As a researcher, I want to find a DNA profile by person name or kit, so that I can register a match quickly.

#### Acceptance Criteria

1. THE DNA_Editor SHALL present each Profile_Picker as a SearchComboBox.
2. WHEN a Profile_Picker is filled, THE DNA_Editor SHALL list the profiles in Swedish_Order of the Profile_Label.
3. THE DNA_Editor SHALL show each profile in a Profile_Picker with its Profile_Label, so that the person name and the kit name are both searchable.
4. WHEN the user types "charlott" into a Profile_Picker, THE Profile_Picker SHALL offer both a profile of Ann-Charlotte and a profile of Charlotte.
5. WHEN the user types "anders" into a Profile_Picker, THE Profile_Picker SHALL offer both a profile of Per-Anders and a profile of Andersson.
6. WHEN a profile is chosen, THE Profile_Picker SHALL return the id of that profile as its current data.

### Requirement 3: Swedish order in person search fields

**User Story:** As a researcher, I want every person search field to list people in Swedish alphabetical order, so that names are found where I expect them.

#### Acceptance Criteria

1. WHEN persons are set, THE Person_Search_Widget SHALL order its entries in Swedish_Order.
2. WHEN persons are set on a SlotSearchControl, THE SlotSearchControl SHALL keep its own search index and selection behavior.
3. WHEN the Parent_Person_Combo is filled, THE person editor SHALL list the persons in Swedish_Order and keep the substring search.
4. WHEN the Person_List_Picker is filled, THE person list widget SHALL list the persons in Swedish_Order and keep the substring search and the event-based labels.

### Requirement 4: Unchanged quality gates

**User Story:** As a maintainer, I want the change to leave the existing quality gates intact, so that nothing regresses.

#### Acceptance Criteria

1. THE change SHALL leave every existing Dataskydd test unchanged in what it asserts.
2. THE test suite SHALL contain tests for Swedish order with å, ä and ö, for substring search and for selection, for each of the pickers in Requirements 1 to 3.
3. WHEN the final verification runs, THE `tests/test_ui` suite and `scripts/run_mandatory_tests.py` SHALL pass.
