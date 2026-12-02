# Design Document

## Overview

`EventEditor._offer_placement_parent_role()` in `slaktbusken/ui/editors/event_editor.py` already pre-fills `participant_role_input` for placement types and tracks its own suggestion in `self._offered_parent_role`. This design generalises that method to a role-suggestion lookup. The lookup returns the placement parent role first, else the family default role. The guard logic (empty or stale only, never overwrite typed text, clear a stale suggestion) stays unchanged.

`PLACEMENT_PARENT_ROLES` is not modified. It also drives plausible-parent filtering (`_current_placement_child_birth_year`) and placement handling in `_update_participants_for_type`-style code (~lines 902, 2286). Family types stay out of it, so family events get no parent filtering.

## Architecture

All changes are inside `event_editor.py`.

1. Add a module-level lookup next to `EVENT_TYPE_ROLES`:

```python
def _suggested_participant_role(event_type: str) -> Optional[str]:
    """Role to pre-fill when adding a participant, or None."""
    parent_role = PLACEMENT_PARENT_ROLES.get(event_type)
    if parent_role:
        return parent_role
    if event_type in FAMILY_EVENT_TYPES:
        return EVENT_TYPE_ROLES.get(event_type)
    return None
```

2. In `_offer_placement_parent_role()`, replace `PLACEMENT_PARENT_ROLES.get(current_type)` with `_suggested_participant_role(current_type)`. Rename the method and `_offered_parent_role` to `_offer_participant_role` and `_offered_role` only if all call sites and existing tests are updated in the same change. Otherwise keep the names and update the docstring.

3. Call sites:
   - Type change handler (~line 949): already calls the method, so switching vigsel, fosterhem and födelse replaces or clears the suggestion.
   - `_on_add_participant` (~line 1211): already re-offers after clearing the field.
   - `_load_event` (~line 1087): `setCurrentIndex` fires the type handler only when the index changes. Add an explicit call at the end of `_load_event` so an edited family event gets the suggestion even when the combo already shows that type.

## Components and Interfaces

- `_suggested_participant_role(event_type) -> Optional[str]`: pure lookup, no Qt dependency.
- `EventEditor._offer_placement_parent_role()`: unchanged signature, uses the lookup.

## Data Models

No data model or file format change. The role is only a UI default; saved participants are unchanged.

## Decisions

- custom_family_event is included with "deltagare", the value from `EVENT_TYPE_ROLES`. No reason was found to exclude it: the role is neutral and the user can overwrite it.
- Single source of truth: family default roles are read from `EVENT_TYPE_ROLES`, so the subject role and the suggested role cannot diverge.
- Family subject auto-add (`is_family_event` branch, ~line 915) is untouched.

## Error Handling

No new error paths. An unknown or empty event type yields `None`, which clears only a stale suggestion.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system, a formal statement about what the system should do.*

### Property 1: Family suggestion equals the subject default role

For any event type in `FAMILY_EVENT_TYPES`, `_suggested_participant_role(type)` equals `EVENT_TYPE_ROLES[type]`.

**Validates: Requirements 1.1, 1.2, 1.3**

### Property 2: Placement suggestions are unchanged and family types are not placement types

For any event type in `PLACEMENT_PARENT_ROLES`, the suggestion equals `PLACEMENT_PARENT_ROLES[type]`, and for any type in `FAMILY_EVENT_TYPES`, the type is not in `PLACEMENT_PARENT_ROLES`.

**Validates: Requirements 3.1, 3.3**

### Property 3: Typed roles survive type changes

For any non-empty role text that differs from the editor's last suggestion and any sequence of event type changes, the Role_Input text stays equal to that text.

**Validates: Requirements 2.1**

### Property 4: Suggestion follows the type

For any sequence of event type changes starting with an empty Role_Input, the Role_Input after each change equals the suggestion for the current type, or is empty when that type has none.

**Validates: Requirements 2.2, 2.3, 2.4**

## Testing Strategy

Example-based Qt tests in `tests/test_ui/test_event_editor_family_roles.py`, following the setup of `test_event_editor_placement_roles.py`. The lookup is a pure function over a small finite domain, so the properties are covered by parametrized examples over all event types instead of generated inputs. Existing tests in `test_event_editor_placement_roles.py`, `test_event_editor_participant_picker.py` and `test_event_editor_performance.py` must keep passing. Dataskydd tests are not changed.
