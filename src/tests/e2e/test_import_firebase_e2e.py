"""
QC-051: Import Firebase Analytics - E2E Tests

Tests verify importing Firebase BigQuery NDJSON creates cases with
aggregated attributes (event_count, session_count, top_event, etc.).
"""

from __future__ import annotations

import json

import allure
import pytest

pytestmark = [
    pytest.mark.e2e,
    allure.epic("QualCoder v2"),
    allure.feature("QC-051 Firebase Analytics Import Pipeline"),
]


@allure.story("QC-051.01-03 Import Firebase BigQuery Export")
class TestImportFirebase:
    @allure.title(
        "AC #1: Import NDJSON creates cases with aggregated attributes and publishes event"
    )
    def test_import_ndjson_creates_cases(self, case_repo, event_bus, tmp_path):
        from src.contexts.exchange.core.commandHandlers.import_firebase import (
            import_firebase,
        )
        from src.contexts.exchange.core.commands import ImportFirebaseCommand
        from src.contexts.exchange.core.events import FirebaseImported

        published = []
        event_bus.subscribe("exchange.firebase_imported", published.append)

        ndjson_file = tmp_path / "firebase_export.json"
        lines = [
            json.dumps(
                {
                    "user_id": "user_042",
                    "event_name": "screen_view",
                    "event_timestamp": "2026-01-10T10:00:00",
                }
            ),
            json.dumps(
                {
                    "user_id": "user_042",
                    "event_name": "feature_used",
                    "event_timestamp": "2026-01-11T12:00:00",
                }
            ),
            json.dumps(
                {
                    "user_id": "user_042",
                    "event_name": "screen_view",
                    "event_timestamp": "2026-01-12T14:00:00",
                }
            ),
            json.dumps(
                {
                    "user_id": "user_043",
                    "event_name": "session_start",
                    "event_timestamp": "2026-02-01T08:00:00",
                }
            ),
            json.dumps(
                {
                    "user_id": "user_043",
                    "event_name": "search",
                    "event_timestamp": "2026-02-01T09:00:00",
                }
            ),
        ]
        ndjson_file.write_text("\n".join(lines))

        with allure.step("Import Firebase NDJSON"):
            result = import_firebase(
                command=ImportFirebaseCommand(source_path=str(ndjson_file)),
                case_repo=case_repo,
                event_bus=event_bus,
            )

        with allure.step("Verify success"):
            assert result.is_success, f"Import failed: {result.error}"

        with allure.step("Verify cases created"):
            cases = case_repo.get_all()
            case_names = {c.name for c in cases}
            assert "user_042" in case_names
            assert "user_043" in case_names

        with allure.step("Verify aggregated attributes"):
            u042 = case_repo.get_by_name("user_042")
            assert u042 is not None
            event_count = u042.get_attribute("event_count")
            assert event_count is not None
            assert event_count.value == 3
            top_event = u042.get_attribute("top_event")
            assert top_event is not None
            assert top_event.value == "screen_view"

        with allure.step("Verify event"):
            assert len(published) == 1
            event = published[0]
            assert isinstance(event, FirebaseImported)
            assert event.cases_created == 2
            assert event.total_events_processed == 5

    @allure.title("AC #5: Import merges with existing cases")
    def test_merge_with_existing_cases(self, case_repo, event_bus, tmp_path):
        from src.contexts.cases.core.entities import AttributeType, Case, CaseAttribute
        from src.contexts.exchange.core.commandHandlers.import_firebase import (
            import_firebase,
        )
        from src.contexts.exchange.core.commands import ImportFirebaseCommand
        from src.shared import CaseId

        # Pre-create a case
        existing_case = Case(
            id=CaseId.new(),
            name="user_042",
            attributes=(
                CaseAttribute(
                    name="custom_note",
                    attr_type=AttributeType.TEXT,
                    value="interview done",
                ),
            ),
        )
        case_repo.save(existing_case)

        ndjson_file = tmp_path / "firebase_export.json"
        lines = [
            json.dumps(
                {
                    "user_id": "user_042",
                    "event_name": "screen_view",
                    "event_timestamp": "2026-01-10T10:00:00",
                }
            ),
        ]
        ndjson_file.write_text("\n".join(lines))

        with allure.step("Import Firebase (merge)"):
            result = import_firebase(
                command=ImportFirebaseCommand(source_path=str(ndjson_file)),
                case_repo=case_repo,
                event_bus=event_bus,
            )

        with allure.step("Verify merge"):
            assert result.is_success
            event = result.data
            assert event.cases_updated == 1
            assert event.cases_created == 0

        with allure.step("Verify existing attributes preserved"):
            u042 = case_repo.get_by_name("user_042")
            assert u042 is not None
            # New Firebase attributes added
            assert u042.get_attribute("event_count") is not None
            # Existing custom attribute preserved
            assert u042.get_attribute("custom_note") is not None

    @allure.title("Import fails with nonexistent file or empty data")
    def test_fails_invalid_input(self, case_repo, event_bus, tmp_path):
        from src.contexts.exchange.core.commandHandlers.import_firebase import (
            import_firebase,
        )
        from src.contexts.exchange.core.commands import ImportFirebaseCommand

        with allure.step("Verify failure with nonexistent file"):
            result = import_firebase(
                command=ImportFirebaseCommand(
                    source_path=str(tmp_path / "missing.json")
                ),
                case_repo=case_repo,
                event_bus=event_bus,
            )
            assert result.is_failure
            assert "FILE_NOT_FOUND" in result.error_code

        with allure.step("Verify failure with empty file"):
            empty_file = tmp_path / "empty.json"
            empty_file.write_text("")
            result = import_firebase(
                command=ImportFirebaseCommand(source_path=str(empty_file)),
                case_repo=case_repo,
                event_bus=event_bus,
            )
            assert result.is_failure
            assert "NO_PROFILES" in result.error_code
