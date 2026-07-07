"""Import service for the Släktbuske anträd-text format.

Thin orchestration around :class:`slaktbusken.anttext.importer.AntextImporter`:
validate the input file, parse and import, run post-import validation, and
format a Swedish-language summary. Mirrors
:class:`slaktbusken.services.import_service.ImportService` but for anträd-text.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from slaktbusken.anttext.importer import AntextImporter
from slaktbusken.anttext.parser import AntextParseError, read_antext_file
from slaktbusken.gedcom.importer import ImportResult
from slaktbusken.model.project import ProjectData
from slaktbusken.services.import_service import ImportError
from slaktbusken.services.validation_service import ValidationService

if TYPE_CHECKING:
    from slaktbusken.services.report_service import ReportService

logger = logging.getLogger(__name__)


class TextImportService:
    """Orchestrates anträd-text import: read → parse → import → validate."""

    def __init__(
        self,
        validation_service: ValidationService,
        report_service: "ReportService | None" = None,
    ) -> None:
        """Initialize with validation and (optional) report services."""
        self._validation_service = validation_service
        self._report_service = report_service

    def run(self, project_data: ProjectData, antext_path: Path) -> ImportResult:
        """Import an anträd-text file into ``project_data`` (in place).

        Args:
            project_data: The project to import into; modified in place.
            antext_path: Path to the anträd-text file.

        Returns:
            An :class:`ImportResult` with counts and warnings.

        Raises:
            FileNotFoundError: If the file does not exist.
            ImportError: If the file is not a file or violates the grammar.
        """
        if not antext_path.exists():
            raise FileNotFoundError(
                f"Anträd-text-filen hittades inte: {antext_path}"
            )
        if not antext_path.is_file():
            raise ImportError(f"Sökvägen är inte en fil: {antext_path}")

        text = read_antext_file(antext_path)

        try:
            importer = AntextImporter(project_data)
            result = importer.import_text(text)
        except AntextParseError as exc:
            raise ImportError(f"Kunde inte tolka anträd-text-filen: {exc}") from exc
        except UnicodeDecodeError as exc:
            raise ImportError(
                f"Kunde inte läsa filen (teckenkodningsfel): {exc}"
            ) from exc

        validation_errors = self._validation_service.validate_project(project_data)
        for error in validation_errors:
            result.warnings.append(
                f"Valideringsvarning ({error.entity_type} "
                f"{error.entity_id}): {error.message}"
            )

        logger.info(
            "Anträd-text-import slutförd: %d personer, %d familjer, "
            "%d händelser, %d platser, %d varningar",
            result.persons_added,
            result.families_added,
            result.events_added,
            result.places_added,
            len(result.warnings),
        )
        return result

    def format_result(self, result: ImportResult) -> str:
        """Format an import result as a Swedish summary (via ReportService)."""
        if self._report_service is not None:
            return self._report_service.format_import_result(result)
        return f"Import slutförd: {result.persons_added} personer tillagda."
