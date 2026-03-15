# QC-031: Apply Codes to Audio/Video — Detailed Implementation Plan

## Overview

Enable researchers and AI agents to apply semantic codes to time ranges in audio/video files. Builds on existing infrastructure: `AVSegment` entity, `TimeRange` value object, `MediaPlayer` widget, `SpeakerDetector`, `AVCodingConfig`.

**Implementation order**: Infrastructure-first (bottom-up), so each layer builds on tested foundations.

---

## Phase 1: AV Segment Persistence (QC-031.03 infra)

### 1A. Database Schema — `cod_av_segment` table

**File: `src/contexts/coding/infra/schema.py`** — Add new table after `cod_segment`:

```python
cod_av_segment = Table(
    "cod_av_segment",
    metadata,
    Column("ctid", String(36), primary_key=True),
    Column("cid", String(36), ForeignKey("cod_code.cid", ondelete="CASCADE"), nullable=False),
    Column("fid", String(36), nullable=False),      # References src_source.id
    Column("start_ms", Integer, nullable=False),
    Column("end_ms", Integer, nullable=False),
    Column("transcript", Text),                       # Transcript excerpt for this range
    Column("memo", Text),
    Column("owner", String(100)),
    Column("date", String(50)),
    Column("important", Integer, default=0),
    Column("source_name", String(255)),               # Denormalized for display
    Index("idx_cod_av_segment_cid", "cid"),
    Index("idx_cod_av_segment_fid", "fid"),
    Index("idx_cod_av_segment_fid_cid", "fid", "cid"),
)
```

### 1B. Repository — `SQLiteAVSegmentRepository`

**File: `src/contexts/coding/infra/av_segment_repository.py`** (NEW)

```python
class SQLiteAVSegmentRepository:
    """SQLAlchemy Core repository for AVSegment entities."""

    def __init__(self, connection: Connection, outbox: OutboxWriter | None = None) -> None: ...

    def get_all(self) -> list[AVSegment]: ...
    def get_by_id(self, segment_id: SegmentId) -> AVSegment | None: ...
    def get_by_source(self, source_id: SourceId) -> list[AVSegment]: ...
    def get_by_code(self, code_id: CodeId) -> list[AVSegment]: ...
    def get_by_source_and_code(self, source_id: SourceId, code_id: CodeId) -> list[AVSegment]: ...
    def save(self, segment: AVSegment) -> None: ...
    def delete(self, segment_id: SegmentId) -> None: ...
    def delete_by_code(self, code_id: CodeId) -> int: ...
    def delete_by_source(self, source_id: SourceId) -> int: ...
    def count_by_code(self, code_id: CodeId) -> int: ...
    def count_by_source(self, source_id: SourceId) -> int: ...

    def _row_to_av_segment(self, row) -> AVSegment:
        return AVSegment(
            id=SegmentId(value=row.ctid),
            source_id=SourceId(value=row.fid),
            code_id=CodeId(value=row.cid),
            time_range=TimeRange(start_ms=row.start_ms, end_ms=row.end_ms),
            transcript=row.transcript,
            memo=row.memo,
            importance=row.important or 0,
            owner=row.owner,
        )
```

Follows exact same pattern as `SQLiteSegmentRepository` — upsert with exists check, outbox writes.

### 1C. Wire into CodingContext

**File: `src/shared/infra/app_context/bounded_contexts.py`** — Add `av_segment_repo` to `CodingContext`:

```python
@dataclass
class CodingContext:
    code_repo: CodeRepositoryProtocol
    category_repo: CategoryRepositoryProtocol
    segment_repo: SegmentRepositoryProtocol
    av_segment_repo: Any  # AVSegmentRepository (added)

    @classmethod
    def create(cls, connection=None):
        from src.contexts.coding.infra.av_segment_repository import SQLiteAVSegmentRepository
        return cls(
            code_repo=SQLiteCodeRepository(connection),
            category_repo=SQLiteCategoryRepository(connection),
            segment_repo=SQLiteSegmentRepository(connection),
            av_segment_repo=SQLiteAVSegmentRepository(connection),
        )
```

### 1D. Wire into MCP context wrapper

**File: `src/shared/infra/mcp_server.py`** — Add `av_segment_repo` property to `_CodingToolsContextWrapper`:

```python
@property
def av_segment_repo(self):
    cc = self._ctx.coding_context
    return cc.av_segment_repo if cc else None
```

---

## Phase 2: Commands & Events (QC-031.03 core)

### 2A. Commands

**File: `src/contexts/coding/core/commands.py`** — Add:

```python
@dataclass(frozen=True)
class ApplyAVCodeCommand:
    """Command to apply a code to a time range in audio/video."""
    code_id: str
    source_id: str
    start_ms: int
    end_ms: int
    transcript: str | None = None
    memo: str | None = None
    importance: int = 0

@dataclass(frozen=True)
class RemoveAVCodeCommand:
    """Command to remove a coded AV segment."""
    segment_id: str
```

### 2B. Events

**File: `src/contexts/coding/core/events.py`** — Add after `SegmentUncoded`:

```python
@dataclass(frozen=True)
class AVSegmentCoded(DomainEvent):
    """A code was applied to a time range in audio/video."""
    event_type: ClassVar[str] = "coding.av_segment_coded"

    segment_id: SegmentId
    code_id: CodeId
    code_name: str
    source_id: SourceId
    source_name: str
    time_range: TimeRange
    transcript: str | None = None
    memo: str | None = None
    owner: str | None = None

    @classmethod
    def create(cls, **kwargs) -> AVSegmentCoded: ...

@dataclass(frozen=True)
class AVSegmentUncoded(DomainEvent):
    """A code was removed from an AV segment."""
    event_type: ClassVar[str] = "coding.av_segment_uncoded"

    segment_id: SegmentId
    code_id: CodeId
    source_id: SourceId

    @classmethod
    def create(cls, **kwargs) -> AVSegmentUncoded: ...
```

Update type aliases:
```python
AVSegmentEvent = AVSegmentCoded | AVSegmentUncoded
SegmentEvent = SegmentCoded | SegmentUncoded | SegmentMemoUpdated
CodingEvent = CodeEvent | CategoryEvent | SegmentEvent | BatchEvent | AVSegmentEvent
```

### 2C. Failure Events

**File: `src/contexts/coding/core/failure_events.py`** — Add:

```python
class AVSegmentNotCoded(FailureEvent):
    event_type: ClassVar[str] = "coding.av_segment_not_coded"

    @classmethod
    def code_not_found(cls, code_id): ...
    @classmethod
    def source_not_found(cls, source_id): ...
    @classmethod
    def invalid_time_range(cls, start_ms, end_ms): ...
    @classmethod
    def overlapping_segment(cls, code_id, source_id, start_ms, end_ms): ...

class AVSegmentNotRemoved(FailureEvent):
    event_type: ClassVar[str] = "coding.av_segment_not_removed"

    @classmethod
    def not_found(cls, segment_id): ...
```

### 2D. Deriver

**File: `src/contexts/coding/core/derivers.py`** — Add:

```python
def derive_apply_code_to_av(
    code_id: CodeId,
    source_id: SourceId,
    start_ms: int,
    end_ms: int,
    transcript: str | None,
    memo: str | None,
    importance: int,
    owner: str | None,
    state: CodingState,
) -> AVSegmentCoded | AVSegmentNotCoded:
    """Derive an AVSegmentCoded event or failure for AV coding."""
    # Check code exists
    # Check source exists
    # Validate TimeRange (start_ms >= 0, end_ms > start_ms)
    # Check for overlapping same-code segments on same source
    # Return AVSegmentCoded.create(...)
```

Also add `derive_remove_av_segment`:
```python
def derive_remove_av_segment(
    segment_id: SegmentId,
    state: CodingState,
) -> AVSegmentUncoded | AVSegmentNotRemoved:
```

**Note:** `CodingState` already has `existing_segments: tuple[Segment, ...]` where `Segment = TextSegment | ImageSegment | AVSegment`. No changes needed to CodingState.

### 2E. Command Handlers

**File: `src/contexts/coding/core/commandHandlers/apply_av_code.py`** (NEW)

```python
@metered_command("apply_av_code")
def apply_av_code(
    command: ApplyAVCodeCommand,
    code_repo: CodeRepository,
    category_repo: CategoryRepository,
    av_segment_repo,  # AVSegmentRepository
    event_bus: EventBus,
    session: Session | None = None,
) -> OperationResult:
    """Apply a code to a time range in audio/video. 5-step pattern."""
    # 1. Parse: code_id, source_id from command
    # 2. Build state: build_coding_state with av_segments
    # 3. Derive: derive_apply_code_to_av(...)
    # 4. Handle failure: publish FailureEvent, return OperationResult.from_failure()
    # 5. Persist: av_segment_repo.save(segment), event_bus.publish(event)
    # Returns OperationResult.ok(data=segment, rollback=RemoveAVCodeCommand(...))

@metered_command("remove_av_segment")
def remove_av_segment(
    command: RemoveAVCodeCommand,
    av_segment_repo,
    code_repo: CodeRepository,
    category_repo: CategoryRepository,
    event_bus: EventBus,
    session: Session | None = None,
) -> OperationResult:
    """Remove a coded AV segment. 5-step pattern."""
```

**File: `src/contexts/coding/core/commandHandlers/_state.py`** — Add helper:

```python
def build_av_coding_state(
    code_repo, category_repo, av_segment_repo,
    source_id=None, source_exists=True,
) -> CodingState:
    """Build CodingState with AV segments instead of text segments."""
```

**File: `src/contexts/coding/core/commandHandlers/__init__.py`** — Export new handlers:

```python
from .apply_av_code import apply_av_code, remove_av_segment
```

Also add query functions:
```python
def get_av_segments_for_source(av_segment_repo, source_id: str) -> list[AVSegment]: ...
```

---

## Phase 3: Signal Bridge for AV Events

### 3A. AV Segment Payload

**File: `src/contexts/coding/interface/signal_bridge.py`** — Add:

```python
@dataclass(frozen=True)
class AVSegmentPayload:
    """Payload for AV segment signals."""
    event_type: str
    segment_id: int
    code_id: int
    source_id: int
    start_ms: int
    end_ms: int
    transcript: str | None = None
    timestamp: datetime = field(default_factory=_now)
```

### 3B. Converters + Signals

```python
class AVSegmentCodedConverter(EventConverter[AVSegmentCoded, AVSegmentPayload]):
    def convert(self, event):
        return AVSegmentPayload(
            event_type="av_segment_coded",
            segment_id=_extract_int(event.segment_id),
            code_id=_extract_int(event.code_id),
            source_id=_extract_int(event.source_id),
            start_ms=event.time_range.start_ms,
            end_ms=event.time_range.end_ms,
            transcript=event.transcript,
        )

class AVSegmentUncodedConverter(EventConverter[AVSegmentUncoded, AVSegmentPayload]): ...
```

Add to `CodingSignalBridge`:
```python
# AV Segment signals
av_segment_coded = Signal(object)
av_segment_uncoded = Signal(object)
```

Register in `_register_converters()`:
```python
self.register_converter("coding.av_segment_coded", AVSegmentCodedConverter(), "av_segment_coded")
self.register_converter("coding.av_segment_uncoded", AVSegmentUncodedConverter(), "av_segment_uncoded")
```

---

## Phase 4: AV Coding ViewModel (QC-031.01-04 presentation)

### 4A. AV Coding Coordinator

**File: `src/contexts/coding/presentation/av_coordinator.py`** (NEW)

```python
class AVCodingCoordinator:
    """Stateful wrapper over AV command handlers for ViewModel use."""

    def __init__(
        self,
        code_repo,
        category_repo,
        av_segment_repo,
        event_bus: EventBus,
        session: Session | None = None,
    ):
        self._code_repo = code_repo
        self._category_repo = category_repo
        self._av_segment_repo = av_segment_repo
        self._event_bus = event_bus
        self._session = session

    def apply_av_code(self, command: ApplyAVCodeCommand) -> OperationResult: ...
    def remove_av_segment(self, command: RemoveAVCodeCommand) -> OperationResult: ...
    def get_av_segments_for_source(self, source_id: str) -> list[AVSegment]: ...
    def get_all_codes(self) -> list[Code]: ...
```

### 4B. AV Coding ViewModel

**File: `src/contexts/coding/presentation/viewmodels/av_coding_viewmodel.py`** (NEW)

```python
class AVCodingViewModel(QObject):
    """ViewModel for AV coding screen. Mirrors TextCodingViewModel pattern."""

    # Signals
    source_loaded = Signal(object)         # Source metadata + transcript
    segments_changed = Signal()            # AV segments list changed
    range_selected = Signal(int, int)      # start_ms, end_ms
    playback_position = Signal(int)        # current_ms (for timeline sync)
    error_occurred = Signal(str)

    def __init__(
        self,
        controller: AVCodingCoordinator,
        signal_bridge: CodingSignalBridge,
    ): ...

    # Public API
    def load_source(self, source_id: str) -> None:
        """Load AV source metadata, transcript, and existing segments."""

    def apply_code(self, code_id: str, start_ms: int, end_ms: int,
                   transcript: str | None = None, memo: str | None = None) -> OperationResult:
        """Apply a code to a time range."""

    def remove_segment(self, segment_id: str) -> OperationResult:
        """Remove an AV segment."""

    def get_segments(self) -> list[AVSegment]:
        """Get all AV segments for the current source."""

    def get_codes(self) -> list[Code]:
        """Get all codes for code tree display."""

    @property
    def current_source_id(self) -> str | None: ...

    @property
    def current_transcript(self) -> str | None: ...
```

---

## Phase 5: CodingTimeline Widget (QC-031.02, QC-031.04)

### 5A. Timeline Widget

**File: `src/shared/presentation/organisms/coding_timeline.py`** (NEW)

```python
class CodingTimeline(QWidget):
    """Timeline widget showing coded AV segments as colored bars.

    Features:
    - Colored bars per code (lane stacking for overlapping codes)
    - Click to seek to position
    - Drag to select time range
    - Current position indicator (playhead)
    - Hover tooltip with code name + time range
    """

    # Signals
    position_clicked = Signal(int)              # Seek to ms
    range_selected = Signal(int, int)           # start_ms, end_ms (drag selection)
    segment_clicked = Signal(str)               # segment_id

    def __init__(self, parent=None): ...

    # Public API
    def set_duration(self, duration_ms: int) -> None: ...
    def set_segments(self, segments: list[dict]) -> None:
        """Set coded segments. Each dict: {id, code_id, code_name, color, start_ms, end_ms}"""
    def set_playhead(self, position_ms: int) -> None: ...
    def set_selection(self, start_ms: int, end_ms: int) -> None: ...
    def clear_selection(self) -> None: ...
    def set_filter_code(self, code_id: str | None) -> None: ...

    # Painting
    def paintEvent(self, event): ...
    def mousePressEvent(self, event): ...
    def mouseMoveEvent(self, event): ...
    def mouseReleaseEvent(self, event): ...
```

**Layout**: Horizontal bar. Top area = playhead + time labels. Middle lanes = code bars (stacked vertically per unique code). Bottom = selection handle area.

---

## Phase 6: AV Coding Screen (QC-031.01-04)

### 6A. TranscriptPanel

**File: `src/contexts/coding/presentation/screens/transcript_panel.py`** (NEW)

```python
class TranscriptPanel(QWidget):
    """Displays transcript with position highlighting and click-to-jump.

    Uses QTextBrowser for rich text display with timestamp-linked paragraphs.
    """

    position_clicked = Signal(int)  # Jump to ms when user clicks timestamp

    def __init__(self, parent=None): ...
    def set_transcript(self, text: str) -> None: ...
    def highlight_position(self, position_ms: int) -> None: ...
    def clear_highlight(self) -> None: ...
```

### 6B. AV Coding Screen

**File: `src/contexts/coding/presentation/screens/av_coding_screen.py`** (NEW)

```python
class AVCodingScreen(QWidget):
    """Main screen for audio/video coding.

    Layout (vertical):
    ┌──────────────────────────────────────────┐
    │  MediaPlayer (top)                       │
    ├──────────────────────────────────────────┤
    │  CodingTimeline (middle)                 │
    ├──────────┬───────────────────────────────┤
    │ CodeTree │ TranscriptPanel (bottom)      │
    │ (left)   │                               │
    └──────────┴───────────────────────────────┘
    """

    # Signal for code creation shortcut (N key)
    code_created = Signal(object)

    def __init__(self, parent=None, viewmodel=None): ...
    def set_viewmodel(self, viewmodel: AVCodingViewModel) -> None: ...

    def _on_source_loaded(self, source_data: dict) -> None: ...
    def _on_segments_changed(self) -> None: ...
    def _on_range_selected(self, start_ms: int, end_ms: int) -> None: ...
    def _on_code_selected(self, code_id: str) -> None: ...
    def _on_apply_code(self) -> None: ...
    def _on_remove_segment(self, segment_id: str) -> None: ...
```

**Connections in screen:**
- `MediaPlayer.position_changed` → `CodingTimeline.set_playhead` + `TranscriptPanel.highlight_position`
- `CodingTimeline.position_clicked` → `MediaPlayer.seek`
- `CodingTimeline.range_selected` → ViewModel `range_selected`
- `CodingTimeline.segment_clicked` → select segment in UI
- `TranscriptPanel.position_clicked` → `MediaPlayer.seek`
- CodeTree item double-click → `ViewModel.apply_code(...)` with current selection

---

## Phase 7: Wiring in main.py

### 7A. Register screen

**File: `src/main.py`** — In screen creation:

```python
from src.contexts.coding.presentation.screens.av_coding_screen import AVCodingScreen

self._screens["av_coding"] = AVCodingScreen()
```

### 7B. Wire ViewModel

In `_wire_viewmodels()`, after the text coding block:

```python
if self._ctx.coding_context:
    av_coordinator = AVCodingCoordinator(
        code_repo=self._ctx.coding_context.code_repo,
        category_repo=self._ctx.coding_context.category_repo,
        av_segment_repo=self._ctx.coding_context.av_segment_repo,
        event_bus=self._ctx.event_bus,
        session=self._ctx.session,
    )
    av_coding_viewmodel = AVCodingViewModel(
        controller=av_coordinator,
        signal_bridge=self._coding_signal_bridge,
    )
    self._screens["av_coding"].set_viewmodel(av_coding_viewmodel)
```

### 7C. Navigation

Wire the CodingToolbar A/V tab (already defined) to switch to `av_coding` screen.

---

## Phase 8: MCP Tools (QC-031.03, QC-031.05, QC-031.06, QC-031.07)

### 8A. AV Coding Tool Definitions

**File: `src/contexts/coding/interface/tool_definitions/av_tools.py`** (NEW)

```python
AV_TOOLS = (
    ToolDefinition(
        name="apply_av_code",
        description="Apply a code to a time range in an audio/video source.",
        parameters=(
            ToolParameter(name="code_id", type="string", required=True, ...),
            ToolParameter(name="source_id", type="string", required=True, ...),
            ToolParameter(name="start_ms", type="integer", required=True, description="Start time in milliseconds"),
            ToolParameter(name="end_ms", type="integer", required=True, description="End time in milliseconds"),
            ToolParameter(name="transcript", type="string", required=False, description="Transcript excerpt for this range"),
            ToolParameter(name="memo", type="string", required=False, ...),
        ),
    ),
    ToolDefinition(
        name="list_av_segments",
        description="List all coded AV segments for a source, with time ranges and codes.",
        parameters=(
            ToolParameter(name="source_id", type="string", required=True, ...),
        ),
    ),
    ToolDefinition(
        name="remove_av_segment",
        description="Remove a coded AV segment by ID.",
        parameters=(
            ToolParameter(name="segment_id", type="string", required=True, ...),
        ),
    ),
    ToolDefinition(
        name="transcribe_media",
        description="Get or generate transcript for an audio/video source. Returns existing fulltext transcript.",
        parameters=(
            ToolParameter(name="source_id", type="string", required=True, ...),
        ),
    ),
    ToolDefinition(
        name="detect_speakers",
        description="Detect speakers in a transcript using pattern-based analysis.",
        parameters=(
            ToolParameter(name="source_id", type="string", required=True, ...),
        ),
    ),
    ToolDefinition(
        name="suggest_codes_for_transcript",
        description="Analyze transcript and suggest codes with time ranges. Returns suggestions for researcher approval.",
        parameters=(
            ToolParameter(name="source_id", type="string", required=True, ...),
            ToolParameter(name="existing_codes_only", type="boolean", required=False, default=True, description="Only suggest existing codes"),
        ),
    ),
)
```

### 8B. AV Tool Handlers

**File: `src/contexts/coding/interface/handlers/av_handlers.py`** (NEW)

```python
def handle_apply_av_code(ctx: HandlerContext, arguments: dict) -> dict:
    """Apply code to AV time range. Delegates to apply_av_code command handler."""

def handle_list_av_segments(ctx: HandlerContext, arguments: dict) -> dict:
    """List AV segments for a source."""

def handle_remove_av_segment(ctx: HandlerContext, arguments: dict) -> dict:
    """Remove AV segment. Delegates to remove_av_segment command handler."""

def handle_transcribe_media(ctx: HandlerContext, arguments: dict) -> dict:
    """Return transcript for AV source. Reads source.fulltext (stub for Whisper later)."""

def handle_detect_speakers(ctx: HandlerContext, arguments: dict) -> dict:
    """Detect speakers using existing SpeakerDetector service."""

def handle_suggest_codes_for_transcript(ctx: HandlerContext, arguments: dict) -> dict:
    """Analyze transcript and suggest codes with time ranges.
    Uses keyword matching against existing codes + transcript content analysis."""

AV_HANDLERS = {
    "apply_av_code": handle_apply_av_code,
    "list_av_segments": handle_list_av_segments,
    "remove_av_segment": handle_remove_av_segment,
    "transcribe_media": handle_transcribe_media,
    "detect_speakers": handle_detect_speakers,
    "suggest_codes_for_transcript": handle_suggest_codes_for_transcript,
}
```

### 8C. Register in ALL_TOOLS

**File: `src/contexts/coding/interface/tool_definitions/__init__.py`** — Add AV tools:

```python
from .av_tools import AV_TOOLS
ALL_TOOLS = {t.name: t for t in CORE_TOOLS + CATEGORY_TOOLS + ... + AV_TOOLS}
```

### 8D. Register handlers in CodingTools

**File: `src/contexts/coding/interface/mcp_tools.py`** — Add AV handlers to CodingTools `_handlers` dict.

### 8E. Add av_segment_repo to HandlerContext

**File: `src/contexts/coding/interface/handlers/base.py`** — Add:

```python
@dataclass
class HandlerContext:
    code_repo: ...
    category_repo: ...
    segment_repo: ...
    av_segment_repo: ...  # NEW
    event_bus: ...
    session: ...
    source_repo: ...
```

---

## Phase 9: MCP Tool Implementation Details

### 9A. `transcribe_media` (QC-031.05)

Stub implementation reading `source.fulltext`:
```python
def handle_transcribe_media(ctx, args):
    source_id = args.get("source_id")
    source = ctx.source_repo.get_by_id(SourceId(value=source_id))
    if source is None:
        return not_found_error(...)
    if source.source_type not in (SourceType.AUDIO, SourceType.VIDEO):
        return fail("Source is not audio/video")

    transcript = source.fulltext or ""
    return OperationResult.ok(data={
        "source_id": source_id,
        "transcript": transcript,
        "has_timestamps": bool(re.search(r'\[\d+:\d+', transcript)),
        "word_count": len(transcript.split()),
    }).to_dict()
```

**AC mapping:**
- AC#1 (transcribe): Returns existing fulltext. Ready for Whisper backend later.
- AC#2 (timestamps): Reports whether timestamps exist. Timestamp parsing is pattern-based.
- AC#3 (edit): Not in scope for MCP tool — editing is a UI-only operation.
- AC#4 (language): Deferred — requires Whisper integration.

### 9B. `detect_speakers` (QC-031.06)

Uses existing `SpeakerDetector`:
```python
def handle_detect_speakers(ctx, args):
    source_id = args.get("source_id")
    source = ctx.source_repo.get_by_id(SourceId(value=source_id))
    transcript = source.fulltext or ""

    from src.contexts.sources.core.services.speaker_detector import SpeakerDetector
    detector = SpeakerDetector()
    speakers = detector.detect(transcript)

    return OperationResult.ok(data={
        "source_id": source_id,
        "speakers": [
            {"name": s.name, "line_count": s.line_count, "first_line": s.first_line}
            for s in speakers
        ],
        "total_speakers": len(speakers),
    }).to_dict()
```

### 9C. `suggest_codes_for_transcript` (QC-031.07)

Keyword-matching approach:
```python
def handle_suggest_codes_for_transcript(ctx, args):
    source_id = args.get("source_id")
    existing_only = args.get("existing_codes_only", True)

    source = ctx.source_repo.get_by_id(SourceId(value=source_id))
    transcript = source.fulltext or ""
    codes = ctx.code_repo.get_all()

    suggestions = []
    # For each code, search transcript for code name mentions
    for code in codes:
        matches = _find_keyword_matches(transcript, code.name)
        for match in matches:
            suggestions.append({
                "code_id": code.id.value,
                "code_name": code.name,
                "start_ms": match.estimated_start_ms,  # Based on position ratio
                "end_ms": match.estimated_end_ms,
                "excerpt": match.context_text,
                "confidence": "keyword_match",
            })

    return OperationResult.ok(data={
        "source_id": source_id,
        "suggestions": suggestions,
        "total_suggestions": len(suggestions),
    }).to_dict()
```

---

## Phase 10: E2E Tests

### 10A. Test File Structure

**File: `src/tests/e2e/test_av_coding_e2e.py`** (NEW)

```python
@allure.story("QC-031.03 Apply Code to Time Range")
class TestApplyAVCode:
    @allure.title("AC #1: Apply code to time range creates AVSegment")
    def test_apply_av_code(self, wired_app): ...

    @allure.title("AC #2: Overlapping same-code segments rejected")
    def test_overlapping_av_segments_rejected(self, wired_app): ...

    @allure.title("AC #3: Remove AV segment")
    def test_remove_av_segment(self, wired_app): ...

    @allure.title("AC #4: AV segment persisted and retrievable")
    def test_av_segment_persistence(self, wired_app): ...

@allure.story("QC-031.04 View Coded Timeline")
class TestListAVSegments:
    @allure.title("AC #1: List segments returns coded time ranges")
    def test_list_av_segments(self, wired_app): ...
```

**File: `src/tests/e2e/test_av_mcp_tools_e2e.py`** (NEW)

```python
@allure.story("QC-031.05 Transcribe Media")
class TestTranscribeMedia:
    @allure.title("AC #1: Transcribe returns source fulltext")
    def test_transcribe_media(self, wired_app): ...

    @allure.title("AC #2: Transcription reports timestamp presence")
    def test_transcribe_reports_timestamps(self, wired_app): ...

@allure.story("QC-031.06 Detect Speakers")
class TestDetectSpeakers:
    @allure.title("AC #1: Detect speakers in transcript")
    def test_detect_speakers(self, wired_app): ...

    @allure.title("AC #2: Speaker labels extracted from transcript")
    def test_speaker_labels(self, wired_app): ...

@allure.story("QC-031.07 Suggest Codes from Transcript")
class TestSuggestCodes:
    @allure.title("AC #1: Suggest codes based on keyword matching")
    def test_suggest_codes(self, wired_app): ...

    @allure.title("AC #3: Suggestions include time ranges")
    def test_suggestions_have_time_ranges(self, wired_app): ...
```

### 10B. Test Fixtures

Add to `conftest.py` or local fixtures:
```python
@pytest.fixture
def av_source(seeded_app):
    """Create an AV source with transcript for testing."""
    source = Source(
        id=SourceId.new(),
        name="interview.mp3",
        source_type=SourceType.AUDIO,
        fulltext="[00:00] Interviewer: Hello, welcome.\n[00:15] Participant: Thank you.\n[00:30] Interviewer: Tell me about your experience.",
    )
    seeded_app.source_repo.save(source)
    return source
```

---

## Phase 11: Documentation

### 11A. API docs

**File: `docs/api/mcp-api.md`** — Add AV Coding section:

| Tool | Description | Parameters |
|------|-------------|------------|
| `apply_av_code` | Apply code to time range | code_id, source_id, start_ms, end_ms, transcript?, memo? |
| `list_av_segments` | List coded AV segments | source_id |
| `remove_av_segment` | Remove AV segment | segment_id |
| `transcribe_media` | Get source transcript | source_id |
| `detect_speakers` | Detect speakers in transcript | source_id |
| `suggest_codes_for_transcript` | Suggest codes with time ranges | source_id, existing_codes_only? |

### 11B. DOC_COVERAGE.md

Update QC-031.01-.07 entries with E2E test counts and documentation status.

---

## Implementation Order (Step-by-Step)

| Step | What | Files | Depends On |
|------|------|-------|------------|
| 1 | Schema + Repository | `schema.py`, `av_segment_repository.py` | — |
| 2 | Wire into CodingContext | `bounded_contexts.py` | Step 1 |
| 3 | Commands + Events + Failure Events | `commands.py`, `events.py`, `failure_events.py` | — |
| 4 | Deriver | `derivers.py` | Step 3 |
| 5 | Command Handlers | `apply_av_code.py`, `__init__.py`, `_state.py` | Steps 1-4 |
| 6 | Signal Bridge (AV events) | `signal_bridge.py` | Step 3 |
| 7 | MCP Tool Definitions | `av_tools.py`, `__init__.py` | — |
| 8 | MCP Tool Handlers | `av_handlers.py`, `base.py`, `mcp_tools.py` | Steps 5, 7 |
| 9 | MCP Server wiring | `mcp_server.py` | Step 8 |
| 10 | E2E Tests (infra + MCP) | `test_av_coding_e2e.py`, `test_av_mcp_tools_e2e.py` | Steps 1-9 |
| 11 | AV Coordinator + ViewModel | `av_coordinator.py`, `av_coding_viewmodel.py` | Steps 5-6 |
| 12 | CodingTimeline widget | `coding_timeline.py` | — |
| 13 | TranscriptPanel | `transcript_panel.py` | — |
| 14 | AV Coding Screen | `av_coding_screen.py` | Steps 11-13 |
| 15 | Wire in main.py | `main.py` | Steps 11-14 |
| 16 | Docs + Task Updates | `mcp-api.md`, `DOC_COVERAGE.md`, backlog tasks | Steps 1-15 |

**Estimated new files**: 9
**Estimated modified files**: 12
**Total E2E tests**: ~15-20

---

## Scope Boundaries

- **Transcription**: Stub using `source.fulltext` — no Whisper integration yet
- **Speaker Detection**: Uses existing `SpeakerDetector` (pattern-based regex, no ML)
- **Code Suggestions**: Keyword matching only — no LLM-based analysis
- **Timeline Widget**: Functional but not pixel-perfect (MVP quality)
- **UI Editing**: AC#3 for QC-031.05 (edit transcription) is deferred — not in MCP scope
- **Language Support**: AC#4 for QC-031.05 deferred — requires Whisper
