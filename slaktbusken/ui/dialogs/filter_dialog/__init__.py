"""Filter dialog package.

Exports the new ``FilterDialog``. The legacy research option constants are
still re-exported until the legacy module is removed (task 13.5).
"""

from slaktbusken.ui.dialogs.filter_dialog.filter_dialog import FilterDialog
from slaktbusken.ui.dialogs.filter_dialog.legacy_filter_dialog import (
    FAMILY_EVENT_TYPES,
    INDIVIDUAL_EVENT_TYPES,
    RESEARCH_ACTION_OPTIONS,
    RESEARCH_EXISTENCE_OPTIONS,
    RESEARCH_STATUS_OPTIONS,
)

__all__ = [
    "FAMILY_EVENT_TYPES",
    "INDIVIDUAL_EVENT_TYPES",
    "RESEARCH_ACTION_OPTIONS",
    "RESEARCH_EXISTENCE_OPTIONS",
    "RESEARCH_STATUS_OPTIONS",
    "FilterDialog",
]
