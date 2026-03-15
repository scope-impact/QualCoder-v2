"""
E2E Tests for AV Coding (QC-031)

Tests audio/video segment persistence, command handlers, and MCP tools.
All dependencies are real (in-memory SQLite, real repos, real event bus).
"""

from __future__ import annotations

import allure
import pytest

from src.contexts.coding.core.entities import (
    AVSegment,
    Code,
    Color,
    TimeRange,
)
from src.contexts.sources.core.entities import Source, SourceType
from src.shared.common.types import CodeId, SegmentId, SourceId

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def av_segment_repo(db_connection):
    """Create a real AV segment repository."""
    from src.contexts.coding.infra.av_segment_repository import (
        SQLiteAVSegmentRepository,
    )

    return SQLiteAVSegmentRepository(db_connection)


@pytest.fixture
def av_source(source_repo):
    """Create an AV source with transcript for testing."""
    source = Source(
        id=SourceId.new(),
        name="interview.mp3",
        source_type=SourceType.AUDIO,
        fulltext=(
            "[00:00] Interviewer: Hello, welcome to the study.\n"
            "[00:15] Participant: Thank you for having me.\n"
            "[00:30] Interviewer: Tell me about your experience.\n"
            "[01:00] Participant: It was very positive overall."
        ),
    )
    source_repo.save(source)
    return source


@pytest.fixture
def av_codes(code_repo):
    """Create codes for AV coding tests."""
    code1 = Code(id=CodeId.new(), name="Greeting", color=Color.from_hex("#00FF00"))
    code2 = Code(id=CodeId.new(), name="Experience", color=Color.from_hex("#FF0000"))
    code_repo.save(code1)
    code_repo.save(code2)
    return code1, code2


# =============================================================================
# Phase 1: AV Segment Repository Tests
# =============================================================================


@allure.story("QC-031.03 Apply Code to Time Range")
class TestAVSegmentRepository:
    """Tests for AV segment persistence (schema + repository)."""

    @allure.title("AC #1: Save and retrieve AV segment")
    def test_save_and_get_by_id(self, av_segment_repo, av_codes, av_source):
        code = av_codes[0]
        segment = AVSegment(
            id=SegmentId.new(),
            source_id=av_source.id,
            code_id=code.id,
            time_range=TimeRange(start_ms=0, end_ms=15000),
            transcript="Hello, welcome to the study.",
            memo="Greeting segment",
        )
        av_segment_repo.save(segment)

        retrieved = av_segment_repo.get_by_id(segment.id)
        assert retrieved is not None
        assert retrieved.id == segment.id
        assert retrieved.source_id == av_source.id
        assert retrieved.code_id == code.id
        assert retrieved.time_range.start_ms == 0
        assert retrieved.time_range.end_ms == 15000
        assert retrieved.transcript == "Hello, welcome to the study."
        assert retrieved.memo == "Greeting segment"

    @allure.title("AC #2: List segments by source")
    def test_get_by_source(self, av_segment_repo, av_codes, av_source):
        code1, code2 = av_codes
        seg1 = AVSegment(
            id=SegmentId.new(),
            source_id=av_source.id,
            code_id=code1.id,
            time_range=TimeRange(start_ms=0, end_ms=15000),
        )
        seg2 = AVSegment(
            id=SegmentId.new(),
            source_id=av_source.id,
            code_id=code2.id,
            time_range=TimeRange(start_ms=30000, end_ms=60000),
        )
        av_segment_repo.save(seg1)
        av_segment_repo.save(seg2)

        segments = av_segment_repo.get_by_source(av_source.id)
        assert len(segments) == 2

    @allure.title("AC #3: Delete AV segment")
    def test_delete_segment(self, av_segment_repo, av_codes, av_source):
        code = av_codes[0]
        segment = AVSegment(
            id=SegmentId.new(),
            source_id=av_source.id,
            code_id=code.id,
            time_range=TimeRange(start_ms=0, end_ms=5000),
        )
        av_segment_repo.save(segment)
        assert av_segment_repo.get_by_id(segment.id) is not None

        av_segment_repo.delete(segment.id)
        assert av_segment_repo.get_by_id(segment.id) is None

    @allure.title("AC #4: Count segments by code")
    def test_count_by_code(self, av_segment_repo, av_codes, av_source):
        code = av_codes[0]
        for i in range(3):
            seg = AVSegment(
                id=SegmentId.new(),
                source_id=av_source.id,
                code_id=code.id,
                time_range=TimeRange(start_ms=i * 10000, end_ms=(i + 1) * 10000),
            )
            av_segment_repo.save(seg)

        assert av_segment_repo.count_by_code(code.id) == 3

    @allure.title("AC #5: Delete all segments by code")
    def test_delete_by_code(self, av_segment_repo, av_codes, av_source):
        code = av_codes[0]
        for i in range(2):
            seg = AVSegment(
                id=SegmentId.new(),
                source_id=av_source.id,
                code_id=code.id,
                time_range=TimeRange(start_ms=i * 10000, end_ms=(i + 1) * 10000),
            )
            av_segment_repo.save(seg)

        deleted = av_segment_repo.delete_by_code(code.id)
        assert deleted == 2
        assert av_segment_repo.count_by_code(code.id) == 0

    @allure.title("AC #6: Update existing segment (upsert)")
    def test_upsert_segment(self, av_segment_repo, av_codes, av_source):
        code = av_codes[0]
        seg_id = SegmentId.new()
        segment = AVSegment(
            id=seg_id,
            source_id=av_source.id,
            code_id=code.id,
            time_range=TimeRange(start_ms=0, end_ms=5000),
            memo="original",
        )
        av_segment_repo.save(segment)

        updated = AVSegment(
            id=seg_id,
            source_id=av_source.id,
            code_id=code.id,
            time_range=TimeRange(start_ms=0, end_ms=5000),
            memo="updated memo",
        )
        av_segment_repo.save(updated)

        retrieved = av_segment_repo.get_by_id(seg_id)
        assert retrieved.memo == "updated memo"


# =============================================================================
# Phase 2: Command Handler Tests
# =============================================================================


@allure.story("QC-031.03 Apply Code to Time Range")
class TestApplyAVCode:
    """Tests for apply_av_code command handler."""

    @allure.title("AC #1: Apply code to time range creates AVSegment")
    def test_apply_av_code_success(
        self, av_segment_repo, code_repo, category_repo, av_codes, av_source, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            apply_av_code,
        )
        from src.contexts.coding.core.commands import ApplyAVCodeCommand

        code = av_codes[0]
        command = ApplyAVCodeCommand(
            code_id=code.id.value,
            source_id=av_source.id.value,
            start_ms=0,
            end_ms=15000,
            transcript="Hello, welcome to the study.",
            memo="Greeting",
        )

        result = apply_av_code(
            command=command,
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )

        assert result.is_success
        segment = result.data
        assert isinstance(segment, AVSegment)
        assert segment.time_range.start_ms == 0
        assert segment.time_range.end_ms == 15000
        assert segment.transcript == "Hello, welcome to the study."

    @allure.title("AC #2: Overlapping same-code segments rejected")
    def test_overlapping_av_segments_rejected(
        self, av_segment_repo, code_repo, category_repo, av_codes, av_source, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            apply_av_code,
        )
        from src.contexts.coding.core.commands import ApplyAVCodeCommand

        code = av_codes[0]

        # First segment
        cmd1 = ApplyAVCodeCommand(
            code_id=code.id.value,
            source_id=av_source.id.value,
            start_ms=0,
            end_ms=20000,
        )
        result1 = apply_av_code(
            command=cmd1,
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )
        assert result1.is_success

        # Overlapping segment with same code
        cmd2 = ApplyAVCodeCommand(
            code_id=code.id.value,
            source_id=av_source.id.value,
            start_ms=10000,
            end_ms=30000,
        )
        result2 = apply_av_code(
            command=cmd2,
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )
        assert not result2.is_success
        assert "OVERLAP" in (result2.error_code or "")

    @allure.title("AC #3: Code not found returns failure")
    def test_apply_av_code_code_not_found(
        self, av_segment_repo, code_repo, category_repo, av_source, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            apply_av_code,
        )
        from src.contexts.coding.core.commands import ApplyAVCodeCommand

        command = ApplyAVCodeCommand(
            code_id="nonexistent",
            source_id=av_source.id.value,
            start_ms=0,
            end_ms=5000,
        )
        result = apply_av_code(
            command=command,
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )
        assert not result.is_success
        assert "NOT_FOUND" in (result.error_code or "")

    @allure.title("AC #4: Invalid time range returns failure")
    def test_apply_av_code_invalid_time_range(
        self, av_segment_repo, code_repo, category_repo, av_codes, av_source, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            apply_av_code,
        )
        from src.contexts.coding.core.commands import ApplyAVCodeCommand

        code = av_codes[0]
        command = ApplyAVCodeCommand(
            code_id=code.id.value,
            source_id=av_source.id.value,
            start_ms=20000,
            end_ms=10000,  # end < start
        )
        result = apply_av_code(
            command=command,
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )
        assert not result.is_success


@allure.story("QC-031.03 Apply Code to Time Range")
class TestRemoveAVSegment:
    """Tests for remove_av_segment command handler."""

    @allure.title("AC #1: Remove AV segment succeeds")
    def test_remove_av_segment(
        self, av_segment_repo, code_repo, category_repo, av_codes, av_source, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            apply_av_code,
            remove_av_segment,
        )
        from src.contexts.coding.core.commands import (
            ApplyAVCodeCommand,
            RemoveAVCodeCommand,
        )

        code = av_codes[0]

        # First create a segment
        create_cmd = ApplyAVCodeCommand(
            code_id=code.id.value,
            source_id=av_source.id.value,
            start_ms=0,
            end_ms=15000,
        )
        create_result = apply_av_code(
            command=create_cmd,
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )
        assert create_result.is_success
        segment_id = create_result.data.id.value

        # Now remove it
        remove_cmd = RemoveAVCodeCommand(segment_id=segment_id)
        result = remove_av_segment(
            command=remove_cmd,
            av_segment_repo=av_segment_repo,
            code_repo=code_repo,
            category_repo=category_repo,
            event_bus=event_bus,
        )
        assert result.is_success
        assert av_segment_repo.get_by_id(SegmentId(value=segment_id)) is None

    @allure.title("AC #2: Remove nonexistent segment fails")
    def test_remove_nonexistent_segment(
        self, av_segment_repo, code_repo, category_repo, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            remove_av_segment,
        )
        from src.contexts.coding.core.commands import RemoveAVCodeCommand

        result = remove_av_segment(
            command=RemoveAVCodeCommand(segment_id="nonexistent"),
            av_segment_repo=av_segment_repo,
            code_repo=code_repo,
            category_repo=category_repo,
            event_bus=event_bus,
        )
        assert not result.is_success


# =============================================================================
# Phase 3: Event Publishing Tests
# =============================================================================


@allure.story("QC-031.03 Apply Code to Time Range")
class TestAVSegmentEvents:
    """Tests that AV coding operations publish domain events."""

    @allure.title("AC #1: apply_av_code publishes AVSegmentCoded event")
    def test_apply_publishes_event(
        self, av_segment_repo, code_repo, category_repo, av_codes, av_source, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            apply_av_code,
        )
        from src.contexts.coding.core.commands import ApplyAVCodeCommand
        from src.contexts.coding.core.events import AVSegmentCoded

        events = []
        event_bus.subscribe("coding.av_segment_coded", lambda e: events.append(e))

        code = av_codes[0]
        command = ApplyAVCodeCommand(
            code_id=code.id.value,
            source_id=av_source.id.value,
            start_ms=0,
            end_ms=15000,
        )
        result = apply_av_code(
            command=command,
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )
        assert result.is_success
        assert len(events) == 1
        assert isinstance(events[0], AVSegmentCoded)
        assert events[0].time_range.start_ms == 0
        assert events[0].time_range.end_ms == 15000

    @allure.title("AC #2: remove_av_segment publishes AVSegmentUncoded event")
    def test_remove_publishes_event(
        self, av_segment_repo, code_repo, category_repo, av_codes, av_source, event_bus
    ):
        from src.contexts.coding.core.commandHandlers.apply_av_code import (
            apply_av_code,
            remove_av_segment,
        )
        from src.contexts.coding.core.commands import (
            ApplyAVCodeCommand,
            RemoveAVCodeCommand,
        )
        from src.contexts.coding.core.events import AVSegmentUncoded

        events = []
        event_bus.subscribe("coding.av_segment_uncoded", lambda e: events.append(e))

        code = av_codes[0]
        create_result = apply_av_code(
            command=ApplyAVCodeCommand(
                code_id=code.id.value,
                source_id=av_source.id.value,
                start_ms=0,
                end_ms=15000,
            ),
            code_repo=code_repo,
            category_repo=category_repo,
            av_segment_repo=av_segment_repo,
            event_bus=event_bus,
        )

        remove_av_segment(
            command=RemoveAVCodeCommand(segment_id=create_result.data.id.value),
            av_segment_repo=av_segment_repo,
            code_repo=code_repo,
            category_repo=category_repo,
            event_bus=event_bus,
        )
        assert len(events) == 1
        assert isinstance(events[0], AVSegmentUncoded)


# =============================================================================
# Phase 4: MCP Tool Tests
# =============================================================================


@allure.story("QC-031.03 Apply Code to Time Range")
class TestAVMCPTools:
    """Tests for AV coding MCP tools (apply, list, remove)."""

    @allure.title("AC #1: apply_av_code MCP tool creates segment")
    def test_apply_av_code_tool(
        self,
        av_segment_repo,
        code_repo,
        category_repo,
        source_repo,
        av_codes,
        av_source,
        event_bus,
    ):
        from src.contexts.coding.interface.handlers.av_handlers import (
            handle_apply_av_code,
        )

        ctx = _make_handler_ctx(
            code_repo, category_repo, av_segment_repo, source_repo, event_bus
        )
        result = handle_apply_av_code(
            ctx,
            {
                "code_id": av_codes[0].id.value,
                "source_id": av_source.id.value,
                "start_ms": 0,
                "end_ms": 15000,
                "transcript": "Hello, welcome.",
            },
        )
        assert result["success"] is True

    @allure.title("AC #2: list_av_segments MCP tool returns segments")
    def test_list_av_segments_tool(
        self,
        av_segment_repo,
        code_repo,
        category_repo,
        source_repo,
        av_codes,
        av_source,
        event_bus,
    ):
        from src.contexts.coding.interface.handlers.av_handlers import (
            handle_apply_av_code,
            handle_list_av_segments,
        )

        ctx = _make_handler_ctx(
            code_repo, category_repo, av_segment_repo, source_repo, event_bus
        )

        # Create a segment first
        handle_apply_av_code(
            ctx,
            {
                "code_id": av_codes[0].id.value,
                "source_id": av_source.id.value,
                "start_ms": 0,
                "end_ms": 15000,
            },
        )

        result = handle_list_av_segments(ctx, {"source_id": av_source.id.value})
        assert result["success"] is True
        assert len(result["data"]) == 1
        assert result["data"][0]["start_ms"] == 0
        assert result["data"][0]["end_ms"] == 15000

    @allure.title("AC #3: remove_av_segment MCP tool removes segment")
    def test_remove_av_segment_tool(
        self,
        av_segment_repo,
        code_repo,
        category_repo,
        source_repo,
        av_codes,
        av_source,
        event_bus,
    ):
        from src.contexts.coding.interface.handlers.av_handlers import (
            handle_apply_av_code,
            handle_remove_av_segment,
        )

        ctx = _make_handler_ctx(
            code_repo, category_repo, av_segment_repo, source_repo, event_bus
        )

        # Create then remove
        create_result = handle_apply_av_code(
            ctx,
            {
                "code_id": av_codes[0].id.value,
                "source_id": av_source.id.value,
                "start_ms": 0,
                "end_ms": 15000,
            },
        )
        segment_id = create_result["data"]["segment_id"]

        result = handle_remove_av_segment(ctx, {"segment_id": segment_id})
        assert result["success"] is True


@allure.story("QC-031.05 Transcribe Media")
class TestTranscribeMedia:
    """Tests for transcribe_media MCP tool."""

    @allure.title("AC #1: Transcribe returns source fulltext")
    def test_transcribe_media(
        self,
        av_segment_repo,
        code_repo,
        category_repo,
        source_repo,
        av_source,
        event_bus,
    ):
        from src.contexts.coding.interface.handlers.av_handlers import (
            handle_transcribe_media,
        )

        ctx = _make_handler_ctx(
            code_repo, category_repo, av_segment_repo, source_repo, event_bus
        )
        result = handle_transcribe_media(ctx, {"source_id": av_source.id.value})
        assert result["success"] is True
        assert "Interviewer: Hello" in result["data"]["transcript"]

    @allure.title("AC #2: Transcription reports timestamp presence")
    def test_transcribe_reports_timestamps(
        self,
        av_segment_repo,
        code_repo,
        category_repo,
        source_repo,
        av_source,
        event_bus,
    ):
        from src.contexts.coding.interface.handlers.av_handlers import (
            handle_transcribe_media,
        )

        ctx = _make_handler_ctx(
            code_repo, category_repo, av_segment_repo, source_repo, event_bus
        )
        result = handle_transcribe_media(ctx, {"source_id": av_source.id.value})
        assert result["data"]["has_timestamps"] is True


@allure.story("QC-031.06 Detect Speakers")
class TestDetectSpeakers:
    """Tests for detect_speakers MCP tool."""

    @allure.title("AC #1: Detect speakers in transcript")
    def test_detect_speakers(
        self,
        av_segment_repo,
        code_repo,
        category_repo,
        source_repo,
        av_source,
        event_bus,
    ):
        from src.contexts.coding.interface.handlers.av_handlers import (
            handle_detect_speakers,
        )

        ctx = _make_handler_ctx(
            code_repo, category_repo, av_segment_repo, source_repo, event_bus
        )
        result = handle_detect_speakers(ctx, {"source_id": av_source.id.value})
        assert result["success"] is True
        assert result["data"]["total_speakers"] >= 2

        names = [s["name"] for s in result["data"]["speakers"]]
        assert "Interviewer" in names
        assert "Participant" in names


@allure.story("QC-031.07 Suggest Codes from Transcript")
class TestSuggestCodes:
    """Tests for suggest_codes_for_transcript MCP tool."""

    @allure.title("AC #1: Suggest codes based on keyword matching")
    def test_suggest_codes(
        self,
        av_segment_repo,
        code_repo,
        category_repo,
        source_repo,
        av_codes,
        av_source,
        event_bus,
    ):
        from src.contexts.coding.interface.handlers.av_handlers import (
            handle_suggest_codes_for_transcript,
        )

        # The transcript contains "experience" and we have an "Experience" code
        ctx = _make_handler_ctx(
            code_repo, category_repo, av_segment_repo, source_repo, event_bus
        )
        result = handle_suggest_codes_for_transcript(
            ctx, {"source_id": av_source.id.value}
        )
        assert result["success"] is True
        # Should find at least one suggestion for "Experience" code
        assert result["data"]["total_suggestions"] >= 1

        # Check suggestion structure
        suggestion = result["data"]["suggestions"][0]
        assert "code_id" in suggestion
        assert "code_name" in suggestion
        assert "excerpt" in suggestion


# =============================================================================
# Helpers
# =============================================================================


def _make_handler_ctx(
    code_repo, category_repo, av_segment_repo, source_repo, event_bus
):
    """Build a HandlerContext with AV segment repo wired in."""
    from src.contexts.coding.infra.suggestion_cache import SuggestionCache

    class _FakeCtx:
        def __init__(self):
            self._event_bus = event_bus
            self._session = None

        @property
        def event_bus(self):
            return self._event_bus

        @property
        def session(self):
            return self._session

        @property
        def coding_context(self):
            return self

        @property
        def sources_context(self):
            return self

        @property
        def code_repo(self):
            return code_repo

        @property
        def category_repo(self):
            return category_repo

        @property
        def segment_repo(self):
            return None

        @property
        def av_segment_repo(self):
            return av_segment_repo

        @property
        def source_repo(self):
            return source_repo

    from src.contexts.coding.interface.handlers.base import HandlerContext

    return HandlerContext(_FakeCtx(), SuggestionCache())
