"""Filter dialog package.

Re-exports the legacy ``FilterDialog`` (and its public constants) so existing
``slaktbusken.ui.dialogs.filter_dialog`` import sites keep working.
"""

from slaktbusken.ui.dialogs.filter_dialog.legacy_filter_dialog import (
    FAMILY_EVENT_TYPES,
    INDIVIDUAL_EVENT_TYPES,
    RESEARCH_ACTION_OPTIONS,
    RESEARCH_EXISTENCE_OPTIONS,
    RESEARCH_STATUS_OPTIONS,
    FilterDialog,
)

__all__ = [
    "FAMILY_EVENT_TYPES",
    "INDIVIDUAL_EVENT_TYPES",
    "RESEARCH_ACTION_OPTIONS",
    "RESEARCH_EXISTENCE_OPTIONS",
    "RESEARCH_STATUS_OPTIONS",
    "FilterDialog",
]
