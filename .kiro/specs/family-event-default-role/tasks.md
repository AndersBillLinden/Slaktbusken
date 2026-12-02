# Implementation Plan: Family Event Default Role

## Overview

Generalise the placement parent role suggestion in the event editor so family events pre-fill the participant role with their default role. `PLACEMENT_PARENT_ROLES` stays unchanged.

## Tasks

- [x] 1. Generalise the participant role suggestion in the event editor
  - [x] 1.1 Add `_suggested_participant_role` and use it in `_offer_placement_parent_role`
    - In `slaktbusken/ui/editors/event_editor.py`, add the lookup (placement parent role first, else `EVENT_TYPE_ROLES` for `FAMILY_EVENT_TYPES`, else `None`)
    - Replace the `PLACEMENT_PARENT_ROLES.get(...)` call in `_offer_placement_parent_role()` with the lookup and update the docstring
    - Add an explicit `_offer_placement_parent_role()` call at the end of `_load_event()` so edited family events get the suggestion
    - Do not add family types to `PLACEMENT_PARENT_ROLES`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3_

- [x] 2. Test the family role suggestion
  - [x] 2.1 Write tests in `tests/test_ui/test_event_editor_family_roles.py`
    - Prefill for vigsel (marriage), skilsmässa (divorce, divorce_filed), förlovning (engagement) and custom_family_event
    - A typed role is not overwritten by a type change
    - Switching vigsel ↔ fosterhem ↔ födelse replaces or clears the suggestion
    - The suggestion is offered again after adding a participant
    - Opening an existing family event pre-fills the role
    - Family events get no parent filtering and `PLACEMENT_PARENT_ROLES` has no family keys
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2_

- [x] 3. Final verification
  - [x] 3.1 Run the UI and mandatory test suites
    - Run `$env:QT_QPA_PLATFORM='offscreen'; $env:PYTHONIOENCODING='utf-8'; python -m pytest tests/test_ui -q -p no:cacheprovider`
    - Run `python scripts/run_mandatory_tests.py`
    - Shell output is often swallowed: redirect output to files under `C:\temp\theme\` and read them back
    - Confirm `test_event_editor_placement_roles.py`, `test_event_editor_participant_picker.py` and `test_event_editor_performance.py` pass
    - Do not weaken any Dataskydd test
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3_

## Notes

- No optional tasks.
- Each task references specific requirements for traceability.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["3.1"] }
  ]
}
```
