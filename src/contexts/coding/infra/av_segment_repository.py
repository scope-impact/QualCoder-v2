"""
Coding Context: AV Segment Repository

SQLAlchemy Core implementation for AVSegment entity persistence.
Maps between domain AVSegment entities and the cod_av_segment table.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import delete, func, select, update

from src.contexts.coding.core.entities import AVSegment, TimeRange
from src.contexts.coding.infra.schema import cod_av_segment
from src.shared.common.types import CodeId, SegmentId, SourceId

if TYPE_CHECKING:
    from sqlalchemy import Connection

    from src.shared.infra.sync.outbox import OutboxWriter

logger = logging.getLogger("qualcoder.coding.infra")


class SQLiteAVSegmentRepository:
    """SQLAlchemy Core implementation of AVSegmentRepository."""

    def __init__(
        self, connection: Connection, outbox: OutboxWriter | None = None
    ) -> None:
        self._conn = connection
        self._outbox = outbox

    def get_all(self) -> list[AVSegment]:
        """Get all AV segments."""
        stmt = select(cod_av_segment).order_by(
            cod_av_segment.c.fid, cod_av_segment.c.start_ms
        )
        result = self._conn.execute(stmt)
        return [self._row_to_av_segment(row) for row in result]

    def get_by_id(self, segment_id: SegmentId) -> AVSegment | None:
        """Get an AV segment by ID."""
        stmt = select(cod_av_segment).where(
            cod_av_segment.c.ctid == segment_id.value
        )
        result = self._conn.execute(stmt)
        row = result.fetchone()
        return self._row_to_av_segment(row) if row else None

    def get_by_source(self, source_id: SourceId) -> list[AVSegment]:
        """Get all AV segments for a source."""
        stmt = (
            select(cod_av_segment)
            .where(cod_av_segment.c.fid == source_id.value)
            .order_by(cod_av_segment.c.start_ms)
        )
        result = self._conn.execute(stmt)
        return [self._row_to_av_segment(row) for row in result]

    def get_by_code(self, code_id: CodeId) -> list[AVSegment]:
        """Get all AV segments with a specific code."""
        stmt = (
            select(cod_av_segment)
            .where(cod_av_segment.c.cid == code_id.value)
            .order_by(cod_av_segment.c.fid, cod_av_segment.c.start_ms)
        )
        result = self._conn.execute(stmt)
        return [self._row_to_av_segment(row) for row in result]

    def get_by_source_and_code(
        self, source_id: SourceId, code_id: CodeId
    ) -> list[AVSegment]:
        """Get AV segments for a source with a specific code."""
        stmt = (
            select(cod_av_segment)
            .where(cod_av_segment.c.fid == source_id.value)
            .where(cod_av_segment.c.cid == code_id.value)
            .order_by(cod_av_segment.c.start_ms)
        )
        result = self._conn.execute(stmt)
        return [self._row_to_av_segment(row) for row in result]

    def save(self, segment: AVSegment) -> None:
        """Save an AV segment (insert or update)."""
        logger.debug(
            "save: %s (code=%s, source=%s)",
            segment.id.value,
            segment.code_id.value,
            segment.source_id.value,
        )
        exists_stmt = select(func.count()).where(
            cod_av_segment.c.ctid == segment.id.value
        )
        exists = self._conn.execute(exists_stmt).scalar() > 0

        if exists:
            stmt = (
                update(cod_av_segment)
                .where(cod_av_segment.c.ctid == segment.id.value)
                .values(
                    cid=segment.code_id.value,
                    fid=segment.source_id.value,
                    start_ms=segment.time_range.start_ms,
                    end_ms=segment.time_range.end_ms,
                    transcript=segment.transcript,
                    memo=segment.memo,
                    owner=segment.owner,
                    important=segment.importance,
                )
            )
        else:
            stmt = cod_av_segment.insert().values(
                ctid=segment.id.value,
                cid=segment.code_id.value,
                fid=segment.source_id.value,
                start_ms=segment.time_range.start_ms,
                end_ms=segment.time_range.end_ms,
                transcript=segment.transcript,
                memo=segment.memo,
                owner=segment.owner,
                date=segment.created_at.isoformat(),
                important=segment.importance,
            )

        self._conn.execute(stmt)

    def delete(self, segment_id: SegmentId) -> None:
        """Delete an AV segment by ID."""
        stmt = delete(cod_av_segment).where(
            cod_av_segment.c.ctid == segment_id.value
        )
        self._conn.execute(stmt)

    def delete_by_code(self, code_id: CodeId) -> int:
        """Delete all AV segments with a code, returns count deleted."""
        count = self.count_by_code(code_id)
        stmt = delete(cod_av_segment).where(cod_av_segment.c.cid == code_id.value)
        self._conn.execute(stmt)
        return count

    def delete_by_source(self, source_id: SourceId) -> int:
        """Delete all AV segments for a source, returns count deleted."""
        count = self.count_by_source(source_id)
        stmt = delete(cod_av_segment).where(cod_av_segment.c.fid == source_id.value)
        self._conn.execute(stmt)
        return count

    def count_by_code(self, code_id: CodeId) -> int:
        """Count AV segments with a specific code."""
        stmt = select(func.count()).where(cod_av_segment.c.cid == code_id.value)
        return self._conn.execute(stmt).scalar()

    def count_by_source(self, source_id: SourceId) -> int:
        """Count AV segments for a specific source."""
        stmt = select(func.count()).where(cod_av_segment.c.fid == source_id.value)
        return self._conn.execute(stmt).scalar()

    def _row_to_av_segment(self, row) -> AVSegment:
        """Map database row to domain AVSegment entity."""
        return AVSegment(
            id=SegmentId(value=row.ctid),
            source_id=SourceId(value=row.fid),
            code_id=CodeId(value=row.cid),
            time_range=TimeRange(start_ms=row.start_ms, end_ms=row.end_ms),
            transcript=row.transcript,
            memo=row.memo,
            importance=row.important or 0,
            owner=row.owner,
            created_at=datetime.fromisoformat(row.date)
            if row.date
            else datetime.now(UTC),
        )
