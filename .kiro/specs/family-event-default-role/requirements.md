# Requirements Document

## Introduction

When a user adds a participant to a family event (for example a vigsel) in the event editor, the participant role input is pre-filled with the default role for that event type. The default is the same value the subject receives from `EVENT_TYPE_ROLES`. The suggestion follows the existing behaviour of the placement parent role suggestion: it never overwrites a typed role and is replaced or cleared when the event type changes.

## Glossary

- **Event_Editor**: The dialog in `slaktbusken/ui/editors/event_editor.py` used to create and edit events.
- **Role_Input**: The text field `participant_role_input` in the Event_Editor where the role of the participant to be added is entered.
- **Family_Event_Type**: An event type listed in `FAMILY_EVENT_TYPES`: marriage, divorce, divorce_filed, engagement, custom_family_event.
- **Placement_Event_Type**: An event type listed in `PLACEMENT_PARENT_ROLES`: foster_home, foster_home_ended, adoption, adoption_ended.
- **Suggested_Role**: The role the Event_Editor pre-fills in the Role_Input for the selected event type.
- **Stale_Suggestion**: A Suggested_Role the Event_Editor placed in the Role_Input for an earlier event type and the user has not edited.
- **Typed_Role**: Any text in the Role_Input that is non-empty and differs from the Stale_Suggestion.

## Requirements

### Requirement 1: Pre-filled role for family events

**User Story:** As a genealogist, I want the role field pre-filled when I add a person to a family event, so that I do not retype "make/maka" for every vigsel.

#### Acceptance Criteria

1. WHEN the selected event type is marriage, divorce or divorce_filed, THE Event_Editor SHALL set the Suggested_Role to "make/maka".
2. WHEN the selected event type is engagement, THE Event_Editor SHALL set the Suggested_Role to "förlovad".
3. WHEN the selected event type is custom_family_event, THE Event_Editor SHALL set the Suggested_Role to "deltagare".
4. WHEN the Event_Editor opens an existing event of a Family_Event_Type, THE Event_Editor SHALL pre-fill the Role_Input with the Suggested_Role for that type.
5. WHEN the user adds a participant to an event of a Family_Event_Type, THE Event_Editor SHALL pre-fill the emptied Role_Input with the Suggested_Role again.

### Requirement 2: Typed roles and type changes

**User Story:** As a genealogist, I want my own role text and my event type changes respected, so that the suggestion never gets in the way.

#### Acceptance Criteria

1. WHILE the Role_Input holds a Typed_Role, THE Event_Editor SHALL keep the Typed_Role unchanged when the event type changes.
2. WHEN the event type changes and the Role_Input is empty or holds a Stale_Suggestion, THE Event_Editor SHALL replace the content with the Suggested_Role of the new type.
3. WHEN the event type changes to a type without a Suggested_Role and the Role_Input holds a Stale_Suggestion, THE Event_Editor SHALL clear the Role_Input.
4. WHEN the event type changes between a Family_Event_Type and a Placement_Event_Type, THE Event_Editor SHALL replace the Stale_Suggestion with the Suggested_Role of the new type.

### Requirement 3: No parent filtering for family events

**User Story:** As a maintainer, I want family events kept out of the parent-plausibility logic, so that adding the default role does not change which persons are offered.

#### Acceptance Criteria

1. THE Event_Editor SHALL keep `PLACEMENT_PARENT_ROLES` limited to Placement_Event_Types.
2. WHILE the selected event type is a Family_Event_Type, THE Event_Editor SHALL offer the participant person list without plausible-parent filtering.
3. THE Event_Editor SHALL keep the existing Suggested_Role values for Placement_Event_Types unchanged.
