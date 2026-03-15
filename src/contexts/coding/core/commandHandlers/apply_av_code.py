"""
Apply AV Code Use Case.

Functional use case for applying a code to a time range in audio/video.
Returns OperationResult with error codes, suggestions, and rollback support.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from src.contexts.coding.core.commandHandlers._state import (
    CategoryRepository,
    CodeRepository,
)
from src.contexts.coding.core.commands import ApplyAVCodeCommand, RemoveAVCodeCommand
from src.contexts.coding.core.derivers import (
    CodingState,
    derive_apply_code_to_av,
    derive_remove_av_segment,
)
from src.contexts.coding.core.entities import AVSegment
from src.contexts.coding.core.events import AVSegmentCoded
from src.shared.common.failure_events import FailureEvent
from src.shared.common.operation_result import OperationResult
from src.shared.common.types import CodeId, SegmentId, SourceId
from src.shared.infra.metrics import metered_command

if TYPE_CHECKING:
    from src.shared.infra.event_bus import EventBus
    from src.shared.infra.session import Session

logger = logging.getLogger("qualcoder.coding.core")


def _build_av_state(
    code_repo: CodeRepository,
    category_repo: CategoryRepository,
    av_segment_repo: Any,
    source_id: SourceId | None = None,
    source_exists: bool = True,
) -> CodingState:
    """Build CodingState with AV segments instead of text segments."""
    codes = tuple(code_repo.get_all())
    categories = tuple(category_repo.get_all()) if category_repo else ()
    segments = (
        tuple(av_segment_repo.get_by_source(source_id))
        if source_id
        else tuple(av_segment_repo.get_all())
    )
    return CodingState(
        existing_codes=codes,
        existing_categories=categories,
        existing_segments=segments,
        source_exists=source_exists,
    )


@metered_command("apply_av_code")
def apply_av_code(
    command: ApplyAVCodeCommand,
    code_repo: CodeRepository,
    category_repo: CategoryRepository,
    av_segment_repo: Any,
    event_bus: EventBus,
    session: Session | None = None,
) -> OperationResult:
    """
    Apply a code to a time range in audio/video.

    5-step DDD command handler pattern:
    1. Parse command
    2. Build state
    3. Derive event
    4. Handle failure
    5. Persist & publish
    """
    logger.debug(
        "apply_av_code: code_id=%s, source_id=%s, range=[%d, %d]",
        command.code_id,
        command.source_id,
        command.start_ms,
        command.end_ms,
    )

    code_id = CodeId(value=command.code_id)
    source_id = SourceId(value=command.source_id)

    state = _build_av_state(
        code_repo,
        category_repo,
        av_segment_repo,
        source_id=source_id,
        source_exists=True,
    )

    result = derive_apply_code_to_av(
        code_id=code_id,
        source_id=source_id,
        start_ms=command.start_ms,
        end_ms=command.end_ms,
        transcript=command.transcript,
        memo=command.memo,
        importance=command.importance,
        owner=None,
        state=state,
    )

    # Handle failure events
    if isinstance(result, FailureEvent):
        logger.error("apply_av_code failed: %s", result.event_type)
        event_bus.publish(result)
        return OperationResult.from_failure(result)

    event: AVSegmentCoded = result

    # Create and persist segment
    segment = AVSegment(
        id=event.segment_id,
        source_id=source_id,
        code_id=code_id,
        time_range=event.time_range,
        transcript=event.transcript,
        memo=event.memo,
        importance=command.importance,
        owner=event.owner,
    )
    av_segment_repo.save(segment)

    event_bus.publish(event)

    logger.info(
        "AV code applied: segment_id=%s, code_id=%s, source_id=%s, range=[%d, %d]",
        segment.id.value,
        code_id.value,
        source_id.value,
        command.start_ms,
        command.end_ms,
    )

    return OperationResult.ok(
        data=segment,
        rollback=RemoveAVCodeCommand(segment_id=segment.id.value),
    )


@metered_command("remove_av_segment")
def remove_av_segment(
    command: RemoveAVCodeCommand,
    av_segment_repo: Any,
    code_repo: CodeRepository,
    category_repo: CategoryRepository,
    event_bus: EventBus,
    session: Session | None = None,
) -> OperationResult:
    """Remove a coded AV segment. 5-step DDD pattern."""
    logger.debug("remove_av_segment: segment_id=%s", command.segment_id)

    segment_id = SegmentId(value=command.segment_id)

    state = _build_av_state(
        code_repo,
        category_repo,
        av_segment_repo,
        source_exists=True,
    )

    result = derive_remove_av_segment(segment_id=segment_id, state=state)

    if isinstance(result, FailureEvent):
        logger.error("remove_av_segment failed: %s", result.event_type)
        event_bus.publish(result)
        return OperationResult.from_failure(result)

    av_segment_repo.delete(segment_id)
    event_bus.publish(result)

    logger.info("AV segment removed: segment_id=%s", segment_id.value)

    return OperationResult.ok(data={"deleted": True, "segment_id": segment_id.value})
