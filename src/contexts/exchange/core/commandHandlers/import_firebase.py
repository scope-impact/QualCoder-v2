"""
Import Firebase Analytics Use Case.

Parses a Firebase BigQuery NDJSON export, aggregates events per user,
and creates/updates Cases with derived attributes.

Attributes per case:
  - event_count (NUMBER)
  - session_count (NUMBER)
  - first_event (TEXT)
  - last_event (TEXT)
  - top_event (TEXT)
  - <event_name>_count (NUMBER) for each distinct event type
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from src.contexts.cases.core.entities import AttributeType, Case, CaseAttribute
from src.contexts.cases.core.events import CaseCreated
from src.contexts.exchange.core.commands import ImportFirebaseCommand
from src.contexts.exchange.core.events import FirebaseImported
from src.contexts.exchange.core.failure_events import ImportFailed
from src.contexts.exchange.infra.firebase_parser import (
    FirebaseProfile,
    parse_firebase_export,
)
from src.shared import CaseId
from src.shared.common.operation_result import OperationResult
from src.shared.infra.metrics import metered_command

if TYPE_CHECKING:
    from src.contexts.cases.core.commandHandlers._state import CaseRepository
    from src.shared.infra.event_bus import EventBus
    from src.shared.infra.session import Session

logger = logging.getLogger("qualcoder.exchange.core")


@metered_command("import_firebase")
def import_firebase(
    command: ImportFirebaseCommand,
    case_repo: CaseRepository,
    event_bus: EventBus,
    session: Session | None = None,
) -> OperationResult:
    """
    Import Firebase Analytics data as Case attributes.

    1. Read NDJSON file
    2. Parse and aggregate events per user
    3. Create or merge cases
    4. Publish event
    """
    logger.debug("import_firebase: path=%s", command.source_path)

    source_path = Path(command.source_path)
    try:
        text = source_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        failure = ImportFailed.firebase_file_not_found(command.source_path)
        event_bus.publish(failure)
        return OperationResult.from_failure(failure)

    parsed = parse_firebase_export(text)

    if not parsed.profiles:
        failure = ImportFailed.firebase_no_profiles()
        event_bus.publish(failure)
        return OperationResult.from_failure(failure)

    cases_created = 0
    cases_updated = 0

    for profile in parsed.profiles:
        attributes = _profile_to_attributes(profile)

        existing = case_repo.get_by_name(profile.user_id)
        if existing is not None:
            for attr in attributes:
                case_repo.save_attribute(existing.id, attr)
            cases_updated += 1
        else:
            case = Case(
                id=CaseId.new(),
                name=profile.user_id,
                attributes=tuple(attributes),
            )
            case_repo.save(case)
            event_bus.publish(CaseCreated.create(name=profile.user_id, case_id=case.id))
            cases_created += 1

    # Base attributes (5) + per-event-name counts vary per profile;
    # report the count from the first profile as representative.
    attr_count = len(_profile_to_attributes(parsed.profiles[0]))

    event = FirebaseImported.create(
        source_path=command.source_path,
        cases_created=cases_created,
        cases_updated=cases_updated,
        attributes_per_case=attr_count,
        total_events_processed=parsed.total_events,
        skipped_lines=parsed.skipped_lines,
    )
    event_bus.publish(event)

    logger.info(
        "Firebase imported: %d created, %d updated, %d events from %s",
        cases_created,
        cases_updated,
        parsed.total_events,
        command.source_path,
    )

    return OperationResult.ok(data=event)


def _profile_to_attributes(profile: FirebaseProfile) -> list[CaseAttribute]:
    """Convert a FirebaseProfile into typed CaseAttributes."""
    attrs = [
        CaseAttribute(
            name="event_count",
            attr_type=AttributeType.NUMBER,
            value=str(profile.event_count),
        ),
        CaseAttribute(
            name="session_count",
            attr_type=AttributeType.NUMBER,
            value=str(profile.session_count),
        ),
        CaseAttribute(
            name="first_event", attr_type=AttributeType.TEXT, value=profile.first_event
        ),
        CaseAttribute(
            name="last_event", attr_type=AttributeType.TEXT, value=profile.last_event
        ),
        CaseAttribute(
            name="top_event", attr_type=AttributeType.TEXT, value=profile.top_event
        ),
    ]
    # Add per-event-name counts
    for name, count in profile.event_counts:
        attrs.append(
            CaseAttribute(name=name, attr_type=AttributeType.NUMBER, value=str(count))
        )
    return attrs
