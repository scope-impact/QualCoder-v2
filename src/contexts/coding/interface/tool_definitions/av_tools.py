"""AV Coding MCP Tool Definitions."""

from .base import ToolDefinition, ToolParameter

AV_TOOLS = (
    ToolDefinition(
        name="apply_av_code",
        description=(
            "Apply a code to a time range in an audio/video source. "
            "Creates a coded segment linking a code to a specific time range."
        ),
        parameters=(
            ToolParameter(
                name="code_id",
                type="string",
                description="ID of the code to apply.",
                required=True,
            ),
            ToolParameter(
                name="source_id",
                type="string",
                description="ID of the audio/video source.",
                required=True,
            ),
            ToolParameter(
                name="start_ms",
                type="integer",
                description="Start time in milliseconds.",
                required=True,
            ),
            ToolParameter(
                name="end_ms",
                type="integer",
                description="End time in milliseconds.",
                required=True,
            ),
            ToolParameter(
                name="transcript",
                type="string",
                description="Transcript excerpt for this time range.",
                required=False,
            ),
            ToolParameter(
                name="memo",
                type="string",
                description="Optional memo for the segment.",
                required=False,
            ),
        ),
    ),
    ToolDefinition(
        name="list_av_segments",
        description=(
            "List all coded AV segments for a source, with time ranges and codes."
        ),
        parameters=(
            ToolParameter(
                name="source_id",
                type="string",
                description="ID of the audio/video source.",
                required=True,
            ),
        ),
    ),
    ToolDefinition(
        name="remove_av_segment",
        description="Remove a coded AV segment by ID.",
        parameters=(
            ToolParameter(
                name="segment_id",
                type="string",
                description="ID of the AV segment to remove.",
                required=True,
            ),
        ),
    ),
    ToolDefinition(
        name="transcribe_media",
        description=(
            "Get the transcript for an audio/video source. "
            "Returns the existing fulltext content and metadata."
        ),
        parameters=(
            ToolParameter(
                name="source_id",
                type="string",
                description="ID of the audio/video source.",
                required=True,
            ),
        ),
    ),
    ToolDefinition(
        name="detect_speakers",
        description=(
            "Detect speakers in a transcript using pattern-based analysis. "
            "Identifies speaker labels and their occurrence counts."
        ),
        parameters=(
            ToolParameter(
                name="source_id",
                type="string",
                description="ID of the source with transcript.",
                required=True,
            ),
        ),
    ),
    ToolDefinition(
        name="suggest_codes_for_transcript",
        description=(
            "Analyze transcript and suggest codes based on keyword matching. "
            "Returns suggestions with excerpts for researcher approval."
        ),
        parameters=(
            ToolParameter(
                name="source_id",
                type="string",
                description="ID of the source to analyze.",
                required=True,
            ),
        ),
    ),
)
