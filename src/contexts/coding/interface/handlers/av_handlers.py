"""
AV Coding Tool Handlers

Handlers for: apply_av_code, list_av_segments, remove_av_segment,
transcribe_media, detect_speakers, suggest_codes_for_transcript.

All mutation handlers delegate to command handlers to ensure proper event publishing.
"""

from __future__ import annotations

import re
from typing import Any

from src.contexts.coding.core.commandHandlers.apply_av_code import (
    apply_av_code,
    remove_av_segment,
)
from src.contexts.coding.core.commands import ApplyAVCodeCommand, RemoveAVCodeCommand
from src.contexts.coding.core.entities import AVSegment
from src.shared.common.operation_result import OperationResult
from src.shared.common.types import SourceId

from .base import HandlerContext, missing_param_error, no_context_error, not_found_error


def _serialize_av_segment(segment: AVSegment) -> dict[str, Any]:
    """Serialize AVSegment entity to JSON-compatible dict."""
    return {
        "segment_id": segment.id.value,
        "source_id": segment.source_id.value,
        "code_id": segment.code_id.value,
        "start_ms": segment.time_range.start_ms,
        "end_ms": segment.time_range.end_ms,
        "duration_ms": segment.time_range.duration_ms,
        "transcript": segment.transcript,
        "memo": segment.memo,
        "importance": segment.importance,
    }


def handle_apply_av_code(
    ctx: HandlerContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Apply a code to a time range in audio/video."""
    code_id = arguments.get("code_id")
    if code_id is None:
        return missing_param_error("APPLY_AV_CODE", "code_id")

    source_id = arguments.get("source_id")
    if source_id is None:
        return missing_param_error("APPLY_AV_CODE", "source_id")

    start_ms = arguments.get("start_ms")
    if start_ms is None:
        return missing_param_error("APPLY_AV_CODE", "start_ms")

    end_ms = arguments.get("end_ms")
    if end_ms is None:
        return missing_param_error("APPLY_AV_CODE", "end_ms")

    if int(start_ms) < 0:
        return OperationResult.fail(
            error="start_ms must be >= 0",
            error_code="APPLY_AV_CODE/INVALID_PARAM",
            suggestions=("Provide a non-negative start_ms value",),
        ).to_dict()

    if int(end_ms) <= int(start_ms):
        return OperationResult.fail(
            error="end_ms must be greater than start_ms",
            error_code="APPLY_AV_CODE/INVALID_PARAM",
            suggestions=("Provide an end_ms value greater than start_ms",),
        ).to_dict()

    if ctx.code_repo is None:
        return no_context_error("APPLY_AV_CODE")

    command = ApplyAVCodeCommand(
        code_id=str(code_id),
        source_id=str(source_id),
        start_ms=int(start_ms),
        end_ms=int(end_ms),
        transcript=arguments.get("transcript"),
        memo=arguments.get("memo"),
    )

    result = apply_av_code(
        command=command,
        code_repo=ctx.code_repo,
        category_repo=ctx.category_repo,
        av_segment_repo=ctx.av_segment_repo,
        event_bus=ctx.event_bus,
        session=ctx.session,
    )

    if result.is_success and result.data:
        return OperationResult.ok(data=_serialize_av_segment(result.data)).to_dict()

    return result.to_dict()


def handle_list_av_segments(
    ctx: HandlerContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """List all coded AV segments for a source."""
    source_id = arguments.get("source_id")
    if source_id is None:
        return missing_param_error("LIST_AV_SEGMENTS", "source_id")

    if ctx.av_segment_repo is None:
        return no_context_error("LIST_AV_SEGMENTS")

    segments = ctx.av_segment_repo.get_by_source(SourceId(value=str(source_id)))
    return OperationResult.ok(
        data=[_serialize_av_segment(s) for s in segments]
    ).to_dict()


def handle_remove_av_segment(
    ctx: HandlerContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Remove a coded AV segment by ID."""
    segment_id = arguments.get("segment_id")
    if segment_id is None:
        return missing_param_error("REMOVE_AV_SEGMENT", "segment_id")

    if ctx.av_segment_repo is None or ctx.code_repo is None:
        return no_context_error("REMOVE_AV_SEGMENT")

    command = RemoveAVCodeCommand(segment_id=str(segment_id))
    result = remove_av_segment(
        command=command,
        av_segment_repo=ctx.av_segment_repo,
        code_repo=ctx.code_repo,
        category_repo=ctx.category_repo,
        event_bus=ctx.event_bus,
        session=ctx.session,
    )

    if result.is_success:
        return OperationResult.ok(
            data={"deleted": True, "segment_id": str(segment_id)}
        ).to_dict()

    return result.to_dict()


def handle_transcribe_media(
    ctx: HandlerContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Return transcript for an AV source (reads source.fulltext)."""
    source_id = arguments.get("source_id")
    if source_id is None:
        return missing_param_error("TRANSCRIBE_MEDIA", "source_id")

    if ctx.source_repo is None:
        return no_context_error("TRANSCRIBE_MEDIA")

    source = ctx.source_repo.get_by_id(SourceId(value=str(source_id)))
    if source is None:
        return not_found_error("TRANSCRIBE_MEDIA", "Source", str(source_id))

    transcript = source.fulltext or ""
    has_timestamps = bool(re.search(r"\[\d+:\d+", transcript))

    return OperationResult.ok(
        data={
            "source_id": str(source_id),
            "transcript": transcript,
            "has_timestamps": has_timestamps,
            "word_count": len(transcript.split()),
        }
    ).to_dict()


def handle_detect_speakers(
    ctx: HandlerContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Detect speakers in a transcript using SpeakerDetector."""
    source_id = arguments.get("source_id")
    if source_id is None:
        return missing_param_error("DETECT_SPEAKERS", "source_id")

    if ctx.source_repo is None:
        return no_context_error("DETECT_SPEAKERS")

    source = ctx.source_repo.get_by_id(SourceId(value=str(source_id)))
    if source is None:
        return not_found_error("DETECT_SPEAKERS", "Source", str(source_id))

    transcript = source.fulltext or ""

    # Strip bracket-enclosed timestamps (e.g. "[00:00]", "[1:23:45]") so they
    # don't get picked up by SpeakerDetector's [Speaker] pattern.
    cleaned = re.sub(r"\[\d+:\d+(?::\d+)?\]\s*", "", transcript)

    from src.contexts.sources.core.services.speaker_detector import SpeakerDetector

    detector = SpeakerDetector(cleaned)
    speakers = detector.detect_speakers()

    return OperationResult.ok(
        data={
            "source_id": str(source_id),
            "speakers": [{"name": s.name, "count": s.count} for s in speakers],
            "total_speakers": len(speakers),
        }
    ).to_dict()


def handle_suggest_codes_for_transcript(
    ctx: HandlerContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Suggest codes for transcript segments based on keyword matching."""
    source_id = arguments.get("source_id")
    if source_id is None:
        return missing_param_error("SUGGEST_CODES", "source_id")

    if ctx.source_repo is None or ctx.code_repo is None:
        return no_context_error("SUGGEST_CODES")

    source = ctx.source_repo.get_by_id(SourceId(value=str(source_id)))
    if source is None:
        return not_found_error("SUGGEST_CODES", "Source", str(source_id))

    transcript = source.fulltext or ""
    codes = ctx.code_repo.get_all()

    suggestions = []
    for code in codes:
        # Case-insensitive keyword search
        pattern = re.compile(re.escape(code.name), re.IGNORECASE)
        for match in pattern.finditer(transcript):
            # Extract context around the match
            start_char = max(0, match.start() - 30)
            end_char = min(len(transcript), match.end() + 30)
            excerpt = transcript[start_char:end_char].strip()

            suggestions.append(
                {
                    "code_id": code.id.value,
                    "code_name": code.name,
                    "excerpt": excerpt,
                    "char_position": match.start(),
                }
            )

    return OperationResult.ok(
        data={
            "source_id": str(source_id),
            "suggestions": suggestions,
            "total_suggestions": len(suggestions),
        }
    ).to_dict()


# Handler registry for AV tools
AV_HANDLERS = {
    "apply_av_code": handle_apply_av_code,
    "list_av_segments": handle_list_av_segments,
    "remove_av_segment": handle_remove_av_segment,
    "transcribe_media": handle_transcribe_media,
    "detect_speakers": handle_detect_speakers,
    "suggest_codes_for_transcript": handle_suggest_codes_for_transcript,
}
