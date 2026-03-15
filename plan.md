# QC-031: Apply Codes to Audio/Video — Implementation Plan

## Overview

Enable researchers and AI agents to apply semantic codes to time ranges in audio/video files. Builds on existing infrastructure: AVSegment entity, TimeRange value object, MediaPlayer widget, MediaExtractor, SpeakerDetector, AVCodingConfig settings.

## What Already Exists

- **Domain:** `AVSegment`, `TimeRange` entities in `coding/core/entities.py`
- **Settings:** `AVCodingConfig` with timestamp/speaker format
- **Media:** `MediaPlayer` widget (VLC/Noop backends)
- **Extraction:** `MediaExtractor` for metadata, `SpeakerDetector` for transcript analysis
- **UI:** `CodingToolbar` with A/V tab defined
- **Source:** `SourceType.AUDIO` and `SourceType.VIDEO` enums

## Implementation Steps (bottom-up)

### Step 1: Infra — AV Segment Persistence

- Add `cod_av_segment` table (ctid, cid, fid, start_ms, end_ms, transcript, memo, owner, date, important, source_name)
- Add `SQLiteAVSegmentRepository` with standard CRUD
- Add `AVSegmentRepository` protocol
- Wire `av_segment_repo` into `CodingContext`

### Step 2: Commands & Events

- `ApplyAVCodeCommand` + `apply_av_code` handler
- `RemoveAVCodeCommand` + handler
- `AVCodeApplied` / `AVCodeRemoved` events

### Step 3: AV Coding ViewModel

- `AVCodingViewModel(QObject)` — load_source, apply_code, remove_segment, set_time_range
- Signals: segments_changed, source_loaded, range_selected

### Step 4: Timeline Widget

- `CodingTimeline(QWidget)` — colored coded range bars, click-to-seek, drag selection, lane stacking

### Step 5: AV Coding Screen

- `AVCodingScreen` — MediaPlayer + CodingTimeline + TranscriptPanel + CodeTree
- Transcript position highlighting, click-to-jump

### Step 6: MCP Tools — AV Coding

- `apply_av_code`, `list_av_segments`, `remove_av_segment`

### Step 7: MCP Tools — Transcription & Speakers

- `transcribe_media` (stub interface, works on source.fulltext)
- `detect_speakers` (uses existing SpeakerDetector)

### Step 8: MCP Tool — Suggest Codes from Transcript

- `suggest_codes_for_transcript` — returns suggestions with time ranges

### Step 9: Wiring + E2E Tests + Docs

- Wire in main.py, register MCP tools
- E2E tests with @allure.story decorators
- Update mcp-api.md, coding.md, DOC_COVERAGE.md

## Scope Notes

- **Transcription:** Stub interface using source.fulltext — ready for Whisper backend later
- **Speaker Detection:** Uses existing SpeakerDetector (pattern-based, no ML)
- **Dependencies:** QC-027.04 (import AV) done, QC-028 (codes) done
