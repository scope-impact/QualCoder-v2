"""
Exchange Infra: Firebase BigQuery JSON Parser

Parses Firebase Analytics BigQuery export (newline-delimited JSON)
and aggregates raw events into per-participant profiles.

Each line is a Firebase event:
  {"user_id": "abc", "event_name": "screen_view", "event_timestamp": "...", ...}

Aggregation produces one row per user_id with summary metrics:
  - event_count: total events
  - session_count: distinct session_id values
  - first_event: earliest timestamp
  - last_event: latest timestamp
  - top_event: most frequent event_name
  - Per event_name counts: screen_view_count, feature_used_count, etc.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from dataclasses import dataclass, field

logger = logging.getLogger("qualcoder.exchange.infra")


@dataclass(frozen=True)
class FirebaseProfile:
    """Aggregated profile for a single Firebase user."""

    user_id: str
    event_count: int
    session_count: int
    first_event: str
    last_event: str
    top_event: str
    event_counts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class FirebaseParseResult:
    """Result of parsing and aggregating Firebase export."""

    profiles: list[FirebaseProfile]
    total_events: int
    skipped_lines: int


def parse_firebase_export(text: str) -> FirebaseParseResult:
    """Parse newline-delimited JSON Firebase export and aggregate per user.

    Args:
        text: Raw NDJSON text (one JSON object per line).

    Returns:
        FirebaseParseResult with aggregated profiles.
    """
    if not text.strip():
        return FirebaseParseResult(profiles=[], total_events=0, skipped_lines=0)

    # Accumulate raw events per user
    user_events: dict[str, list[dict]] = {}
    total_events = 0
    skipped_lines = 0

    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            skipped_lines += 1
            logger.debug("Skipped non-JSON line: %s", line[:80])
            continue

        user_id = _extract_user_id(event)
        if not user_id:
            skipped_lines += 1
            continue

        user_events.setdefault(user_id, []).append(event)
        total_events += 1

    # Aggregate per user
    profiles = []
    for user_id, events in sorted(user_events.items()):
        profile = _aggregate_user(user_id, events)
        profiles.append(profile)

    return FirebaseParseResult(
        profiles=profiles,
        total_events=total_events,
        skipped_lines=skipped_lines,
    )


def _extract_user_id(event: dict) -> str | None:
    """Extract user identifier from a Firebase event.

    Supports both raw BigQuery export format and simplified JSON.
    """
    # Try common field names
    for key in ("user_id", "user_pseudo_id", "userId"):
        val = event.get(key)
        if val:
            return str(val).strip()
    return None


def _extract_timestamp(event: dict) -> str:
    """Extract timestamp string from a Firebase event."""
    for key in ("event_timestamp", "timestamp", "event_date"):
        val = event.get(key)
        if val:
            return str(val)
    return ""


def _extract_session_id(event: dict) -> str | None:
    """Extract session ID from event params if available."""
    # Check top-level
    sid = event.get("session_id") or event.get("ga_session_id")
    if sid:
        return str(sid)

    # Check nested event_params
    params = event.get("event_params")
    if isinstance(params, list):
        for param in params:
            if isinstance(param, dict) and param.get("key") in (
                "ga_session_id",
                "session_id",
            ):
                value = param.get("value", {})
                if isinstance(value, dict):
                    return str(
                        value.get("int_value")
                        or value.get("string_value")
                        or ""
                    )
                return str(value) if value else None
    elif isinstance(params, dict):
        return str(
            params.get("ga_session_id") or params.get("session_id") or ""
        ) or None

    return None


def _aggregate_user(user_id: str, events: list[dict]) -> FirebaseProfile:
    """Aggregate a list of raw events into a FirebaseProfile."""
    event_names: list[str] = []
    timestamps: list[str] = []
    session_ids: set[str] = set()

    for ev in events:
        name = ev.get("event_name", "unknown")
        event_names.append(name)

        ts = _extract_timestamp(ev)
        if ts:
            timestamps.append(ts)

        sid = _extract_session_id(ev)
        if sid:
            session_ids.add(sid)

    name_counts = Counter(event_names)
    top_event = name_counts.most_common(1)[0][0] if name_counts else "unknown"

    sorted_ts = sorted(timestamps) if timestamps else ["", ""]

    # Build per-event-name count dict
    event_count_dict = {
        f"{name}_count": count for name, count in name_counts.most_common()
    }

    return FirebaseProfile(
        user_id=user_id,
        event_count=len(events),
        session_count=len(session_ids) if session_ids else 1,
        first_event=sorted_ts[0],
        last_event=sorted_ts[-1],
        top_event=top_event,
        event_counts=event_count_dict,
    )
