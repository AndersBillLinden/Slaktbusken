# Design Document

## Overview

Three changes make person pickers searchable and Swedish-sorted without new dependencies:

1. The event editor participant picker and the DNA editor Profil 1/2 pickers become `SearchComboBox` instances.
2. The existing type-to-search fields (`PersonSearchWidget`, parent picker in `person_editor.py`, person picker in `person_list_widget.py`) sort their entries.
3. A small helper provides the shared sort, so that every picker orders entries identically.

Language: Python 3 with PySide6. No new dependencies and no edits to generated `ui_*.py` files.

## Architecture

```mermaid
flowchart LR
    SK[swedish_sort_key<br/>residence_query.py] --> H[sort_by_display_text helper]
    H --> EE[EventEditor participant picker]
    H --> DE[DnaEditor Profil 1/2]
    H --> PSW[PersonSearchWidget]
    H --> PE[person_editor parent combo]
    H --> PL[person_list_widget combo]
    SCB[SearchComboBox] --> EE
    SCB --> DE
```

## Components and Interfaces

### Sort helper

Add to `slaktbusken/ui/widgets/search_combo_box.py`:

```python
from typing import Callable, Iterable, TypeVar
from slaktbusken.services.residence_query import swedish_sort_key

T = TypeVar("T")

def sort_by_display_text(
    items: Iterable[T],
    text_of: Callable[[T], str],
    id_of: Callable[[T], str],
) -> list[T]:
    """Items in Swedish order of their display text, id as tiebreak."""
    return sorted(items, key=lambda i: (swedish_sort_key(text_of(i)), id_of(i)))
```

The sort never mutates the project data; it returns a new list.

### Item 1: Event editor

- In `EventEditor.__init__`, before `_populate_combos`, create a `SearchComboBox`, swap it into `participant_edit_layout` in place of the generated `participant_person_combo` (`layout.replaceWidget`, then `deleteLater` on the old widget), and assign it to `self.participant_person_combo`. Copy size policy and tooltip from the old widget. If the generated tab order or buddy refers to the old widget, re-set it.
- `_refresh_participant_person_combo()` keeps its empty first item, `_LifeYearIndex`, plausible-parent filtering and `self._participant_combo_rows` cache. It sorts the surviving rows with `sort_by_display_text` before adding them, and the cache holds the rows in the same sorted order. Reset to index 0 stays.
- `_on_add_participant` keeps reading `currentData()`. An empty or unresolved text yields the empty item, which `_on_add_participant` already ignores.
- Tests using `findData`, `setCurrentIndex` and `itemText` keep working because the widget is still a `QComboBox`. `_expected_rows` in `test_event_editor_performance.py` is changed to the sorted order.

### Item 2: DNA editor

- Create two `SearchComboBox` instances and swap them in with the existing `_replace_form_field(layout, old, new)`, in `DnaEditor.__init__` before the first `_refresh_profile_combos()`. Keep the attribute names `match_profile1_combo` and `match_profile2_combo`.
- `_refresh_profile_combos()` fills the two match combos with `_profile_display_label(profile, project_data)` as text and `profile.id` as data. The helper in `dna_match_dialog.py` is imported rather than copied; if the import is circular, move it to a neutral module (for example `slaktbusken/ui/widgets/dna_labels.py`) and re-export it from the dialog module. Entries are sorted with `sort_by_display_text`. The placeholder item stays first. The current selection is restored by `currentData()` after the refill.
- The label contains the kit name, so `test_dna_editor_profile_person_fix.py:190` ("Synligt Namn") still passes.
- Other combos in `_refresh_profile_combos()` keep their current behavior.

### Item 3: Existing fields

- `PersonSearchWidget.set_persons()` sorts the persons with `sort_by_display_text` before it builds the names. `SlotSearchControl` uses its own `PersonSearchIndex` model; the sort is applied only in the base `set_persons`, and the subclass is checked by its existing tests.
- `_populate_parent_person_combo()` sorts the persons before adding them. The `QCompleter` with `MatchContains` stays.
- `_populate_person_combo()` in `person_list_widget.py` sorts the persons, keeps the `events_by_participant` labels and the completer, and sorts by the final label text.

## Data Models

No data model or file format changes. Sorting affects only the order of combo entries.

## Error Handling

- IF a profile has no owning person, THEN the label is the kit part only, as `_profile_display_label` already does.
- IF the typed text matches no entry, THEN `SearchComboBox` resets the text to the current choice, so `currentData()` always matches the display.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Pickers list entries in Swedish order

For any set of persons or profiles (names drawn from letters including å, ä, ö, mixed case, hyphens and duplicates), the entries of each picker, ignoring the empty first item, appear in non-decreasing order of `swedish_sort_key` of their text, with the id as tiebreak, regardless of the order in the project data.

**Validates: Requirements 1.2, 2.2, 3.1, 3.3, 3.4**

### Property 2: Substring search finds every containing entry

For any list of entry texts and any non-empty typed text, `SearchComboBox.matching_indexes(text)` returns exactly the indexes of the entries whose casefolded text contains the casefolded typed text.

**Validates: Requirements 1.3, 2.4, 2.5**

### Property 3: Profile label holds person name and kit

For any DNA profile with an owning person and a kit name, the Profile_Label contains both the person's name and the kit name.

**Validates: Requirements 2.3**

## Testing Strategy

- Property tests use Hypothesis (already present in the repo, see `.hypothesis`), at least 100 examples each. Tag format: **Feature: person-picker-search-sort, Property N: ...**.
- Example tests cover the "charlott" and "anders" searches, selection through `setCurrentIndex` and `currentData()`, Enter not pressing OK, the empty first item and reset after add, the plausible-parent filter, and `SlotSearchControl` still working.
- Widgets are tested with `QT_QPA_PLATFORM=offscreen`.
- Dataskydd tests are neither edited nor loosened.
