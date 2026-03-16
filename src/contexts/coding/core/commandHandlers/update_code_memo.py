"""
Update Code Memo Use Case.

Functional use case for updating a code's memo.
Returns OperationResult with error codes, suggestions, and rollback support.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from src.contexts.coding.core.commandHandlers._state import (
    CategoryRepository,
    CodeRepository,
    SegmentRepository,
    build_coding_state,
)
from src.contexts.coding.core.commands import UpdateCodeMemoCommand
from src.contexts.coding.core.derivers import derive_update_code_memo
from src.contexts.coding.core.events import CodeMemoUpdated
from src.shared.common.failure_events import FailureEvent
from src.shared.common.operation_result import OperationResult
from src.shared.common.types import CodeId
from src.shared.infra.metrics import metered_command

if TYPE_CHECKING:
    from src.shared.infra.event_bus import EventBus
    from src.shared.infra.session import Session

logger = logging.getLogger("qualcoder.coding.core")


@metered_command("update_code_memo")
def update_code_memo(
    command: UpdateCodeMemoCommand,
    code_repo: CodeRepository,
    category_repo: CategoryRepository,
    segment_repo: SegmentRepository,
    event_bus: EventBus,
    session: Session | None = None,
) -> OperationResult:
    """
    Update a code's memo.

    Args:
        command: Command with code ID and new memo
        code_repo: Repository for codes
        category_repo: Repository for categories
        segment_repo: Repository for segments
        event_bus: Event bus for publishing events

    Returns:
        OperationResult with CodeMemoUpdated event on success, or error details on failure
    """
    logger.debug("update_code_memo: code_id=%s", command.code_id)

    state = build_coding_state(code_repo, category_repo, segment_repo)
    code_id = CodeId(value=command.code_id)

    result = derive_update_code_memo(
        code_id=code_id,
        new_memo=command.new_memo,
        state=state,
    )

    # Handle failure events
    if isinstance(result, FailureEvent):
        logger.error("update_code_memo failed: %s", result.event_type)
        event_bus.publish(result)
        return OperationResult.from_failure(result)

    event: CodeMemoUpdated = result

    # Update entity
    code = code_repo.get_by_id(code_id)
    if code is None:
        logger.error(
            "update_code_memo failed: code not found after validation, code_id=%s",
            code_id,
        )
        return OperationResult.fail(
            error="Code not found after validation",
            error_code="CODE_NOT_FOUND",
        )
    updated_code = code.with_memo(event.new_memo)
    code_repo.save(updated_code)

    event_bus.publish(event)

    logger.info("Code memo updated: code_id=%s", command.code_id)

    return OperationResult.ok(
        data=event,
        rollback=UpdateCodeMemoCommand(
            code_id=command.code_id, new_memo=event.old_memo
        ),
    )
