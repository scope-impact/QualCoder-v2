"""
Add Text Source Use Case

Functional use case for adding a text source directly (no file import).
Used by AI agents to programmatically add text content to the project.
Returns OperationResult with error codes, suggestions, and rollback support.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from src.contexts.projects.core.commands import (
    AddTextSourceCommand,
    RemoveSourceCommand,
)
from src.contexts.projects.core.entities import Source, SourceStatus, SourceType
from src.contexts.projects.core.events import SourceAdded
from src.contexts.projects.core.invariants import is_source_name_unique
from src.contexts.sources.core.commandHandlers._state import SourceRepository
from src.shared.common.operation_result import OperationResult
from src.shared.common.types import SourceId
from src.shared.infra.metrics import metered_command
from src.shared.infra.state import ProjectState

if TYPE_CHECKING:
    from src.shared.infra.event_bus import EventBus
    from src.shared.infra.session import Session

logger = logging.getLogger("qualcoder.sources.core")


@metered_command("add_text_source")
def add_text_source(
    command: AddTextSourceCommand,
    state: ProjectState,
    source_repo: SourceRepository | None,
    event_bus: EventBus,
    session: Session | None = None,
) -> OperationResult:
    """
    Add a text source directly to the current project (no file import).

    Functional use case following 5-step pattern:
    1. Validate project is open and inputs are valid
    2. Validate name uniqueness (invariant)
    3. Create Source entity with TEXT type
    4. Persist to repository
    5. Publish SourceAdded event

    Args:
        command: Command with source name, content, and optional metadata
        state: Project state cache
        source_repo: Repository for source operations
        event_bus: Event bus for publishing events

    Returns:
        OperationResult with Source entity on success, or error details on failure
    """
    logger.debug("add_text_source: name=%s, origin=%s", command.name, command.origin)
    # Step 1: Validate project is open
    if state.project is None:
        logger.error("add_text_source: no project is currently open")
        return OperationResult.fail(
            error="No project is currently open",
            error_code="SOURCE_NOT_ADDED/NO_PROJECT",
            suggestions=("Open a project first",),
        )

    # Validate name
    name = command.name.strip() if command.name else ""
    if not name:
        logger.error("add_text_source: source name is empty")
        return OperationResult.fail(
            error="Source name cannot be empty",
            error_code="SOURCE_NOT_ADDED/EMPTY_NAME",
            suggestions=("Provide a non-empty source name",),
        )

    # Validate content (None is rejected; empty string is allowed for new documents)
    if command.content is None:
        logger.error("add_text_source: source content is None")
        return OperationResult.fail(
            error="Source content cannot be None",
            error_code="SOURCE_NOT_ADDED/EMPTY_CONTENT",
            suggestions=("Provide text content (empty string is allowed)",),
        )

    # Step 2: Check name uniqueness (invariant)
    existing_sources = tuple(source_repo.get_all()) if source_repo else ()
    if not is_source_name_unique(name, existing_sources):
        logger.error("add_text_source: duplicate source name=%s", name)
        return OperationResult.fail(
            error=f"Source with name '{name}' already exists",
            error_code="SOURCE_NOT_ADDED/DUPLICATE_NAME",
            suggestions=(
                "Use a different name",
                "Check existing sources with list_sources",
            ),
        )

    # Step 3: Create Source entity
    source_id = SourceId.new()
    file_path = Path(f"agent://{name}")
    file_size = len(command.content)

    source = Source(
        id=source_id,
        name=name,
        source_type=SourceType.TEXT,
        status=SourceStatus.IMPORTED,
        file_path=file_path,
        file_size=file_size,
        origin=command.origin,
        memo=command.memo,
        fulltext=command.content,
    )

    event = SourceAdded.create(
        source_id=source_id,
        name=name,
        source_type=SourceType.TEXT,
        file_path=file_path,
        file_size=file_size,
        origin=command.origin,
        memo=command.memo,
        owner=None,
    )

    # Step 4: Persist to repository (source of truth)
    if source_repo:
        source_repo.save(source)

    # Step 5: Publish event
    event_bus.publish(event)

    logger.info(
        "add_text_source: added text source name=%s, id=%s", source.name, source.id
    )
    return OperationResult.ok(
        data=source,
        rollback=RemoveSourceCommand(source_id=source.id.value),
    )
