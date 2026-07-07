"""Export service for the Släktbuske anträd-text format.

Thin orchestration around :class:`slaktbusken.anttext.exporter.AntextExporter`:
build the anträd-text for the project's main person, write it to disk, and
format a Swedish-language summary via :class:`ReportService`.
"""

from __future__ import annotations

import logging
from pathlib import Path

from slaktbusken.anttext.exporter import AntextExporter
from slaktbusken.gedcom.exporter import ExportResult
from slaktbusken.model.project import ProjectData
from slaktbusken.services.report_service import ReportService

logger = logging.getLogger(__name__)


class TextExportService:
    """Orchestrates anträd-text export."""

    def __init__(self, report_service: ReportService) -> None:
        """Initialise with a report service for summary formatting."""
        self._report_service = report_service

    def run(self, project_data: ProjectData, output_path: Path) -> ExportResult:
        """Export ``project_data`` to ``output_path`` as anträd-text.

        Args:
            project_data: The complete project data to export.
            output_path: File path to write the anträd-text to.

        Returns:
            An :class:`ExportResult` with counts, omissions, and warnings.
        """
        logger.info("Startar anträd-text-export till %s", output_path)
        exporter = AntextExporter()
        result = exporter.export(project_data, output_path)
        logger.info(
            "Anträd-text-export klar: %s",
            self._report_service.format_export_result(result),
        )
        return result
