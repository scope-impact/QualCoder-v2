"""
Exchange Infra: Firebase Parser Tests

Tests for parsing and aggregating Firebase BigQuery export NDJSON.
"""

from __future__ import annotations

import json

import allure
import pytest

pytestmark = [pytest.mark.unit]


@allure.epic("QualCoder v2")
@allure.feature("QC-051 Firebase Analytics Import Pipeline")
@allure.story("QC-051.02 Firebase BigQuery JSON Parser")
class TestFirebaseParser:
    """Tests for Firebase NDJSON parser."""

    @allure.title("Parses NDJSON with multiple users and aggregates profiles")
    def test_parse_multiple_users(self):
        from src.contexts.exchange.infra.firebase_parser import parse_firebase_export

        lines = [
            json.dumps(
                {
                    "user_id": "u001",
                    "event_name": "screen_view",
                    "event_timestamp": "2026-01-10T10:00:00",
                }
            ),
            json.dumps(
                {
                    "user_id": "u001",
                    "event_name": "screen_view",
                    "event_timestamp": "2026-01-11T12:00:00",
                }
            ),
            json.dumps(
                {
                    "user_id": "u001",
                    "event_name": "feature_used",
                    "event_timestamp": "2026-01-12T14:00:00",
                }
            ),
            json.dumps(
                {
                    "user_id": "u002",
                    "event_name": "session_start",
                    "event_timestamp": "2026-02-01T08:00:00",
                }
            ),
        ]
        text = "\n".join(lines)

        result = parse_firebase_export(text)

        assert len(result.profiles) == 2
        assert result.total_events == 4
        assert result.skipped_lines == 0

        u001 = result.profiles[0]
        assert u001.user_id == "u001"
        assert u001.event_count == 3
        assert u001.top_event == "screen_view"
        assert u001.first_event == "2026-01-10T10:00:00"
        assert u001.last_event == "2026-01-12T14:00:00"
        counts = dict(u001.event_counts)
        assert counts["screen_view_count"] == 2
        assert counts["feature_used_count"] == 1

        u002 = result.profiles[1]
        assert u002.user_id == "u002"
        assert u002.event_count == 1

    @allure.title("Empty input returns empty result")
    def test_parse_empty(self):
        from src.contexts.exchange.infra.firebase_parser import parse_firebase_export

        result = parse_firebase_export("")
        assert len(result.profiles) == 0
        assert result.total_events == 0

    @allure.title("Skips malformed lines and events without user_id")
    def test_skips_bad_lines(self):
        from src.contexts.exchange.infra.firebase_parser import parse_firebase_export

        lines = [
            "not json at all",
            json.dumps({"event_name": "orphan"}),  # no user_id
            json.dumps({"user_id": "u001", "event_name": "valid"}),
        ]
        text = "\n".join(lines)

        result = parse_firebase_export(text)
        assert len(result.profiles) == 1
        assert result.total_events == 1
        assert result.skipped_lines == 2

    @allure.title("Supports user_pseudo_id field name")
    def test_user_pseudo_id(self):
        from src.contexts.exchange.infra.firebase_parser import parse_firebase_export

        text = json.dumps({"user_pseudo_id": "pseudo_001", "event_name": "page_view"})
        result = parse_firebase_export(text)
        assert len(result.profiles) == 1
        assert result.profiles[0].user_id == "pseudo_001"

    @allure.title("Extracts session IDs from nested event_params")
    def test_session_extraction(self):
        from src.contexts.exchange.infra.firebase_parser import parse_firebase_export

        lines = [
            json.dumps(
                {
                    "user_id": "u001",
                    "event_name": "screen_view",
                    "event_params": [
                        {"key": "ga_session_id", "value": {"int_value": 100}},
                    ],
                }
            ),
            json.dumps(
                {
                    "user_id": "u001",
                    "event_name": "screen_view",
                    "event_params": [
                        {"key": "ga_session_id", "value": {"int_value": 200}},
                    ],
                }
            ),
        ]
        text = "\n".join(lines)

        result = parse_firebase_export(text)
        assert result.profiles[0].session_count == 2
