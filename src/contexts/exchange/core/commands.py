"""
Exchange Context: Commands

Input DTOs for import/export operations.
Frozen dataclasses with primitive types only.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Default color for imported codes when the source format has no color info.
DEFAULT_IMPORT_COLOR = "#808080"


@dataclass(frozen=True)
class ExportCodebookCommand:
    """Command to export the codebook as a document."""

    output_path: str
    include_memos: bool = True


@dataclass(frozen=True)
class ImportCodeListCommand:
    """Command to import codes from a plain-text code list."""

    source_path: str


@dataclass(frozen=True)
class ImportSurveyCSVCommand:
    """Command to import survey data from a CSV file."""

    source_path: str
    name_column: str | None = None  # Defaults to first column


@dataclass(frozen=True)
class ExportCodedHTMLCommand:
    """Command to export coded text as HTML."""

    output_path: str
    source_id: str | None = None  # None = all sources


@dataclass(frozen=True)
class ExportRefiQdaCommand:
    """Command to export project in REFI-QDA format (.qdpx)."""

    output_path: str
    project_name: str = "QualCoder Project"


@dataclass(frozen=True)
class ImportRefiQdaCommand:
    """Command to import a REFI-QDA project (.qdpx)."""

    source_path: str


@dataclass(frozen=True)
class ImportFirebaseCommand:
    """Command to import Firebase Analytics BigQuery export (NDJSON).

    Aggregates raw events per user into Case attributes.
    """

    source_path: str
    id_column: str | None = None  # Field name for user ID; auto-detected if None


@dataclass(frozen=True)
class ImportRqdaCommand:
    """Command to import an RQDA project (.rqda SQLite database)."""

    source_path: str
