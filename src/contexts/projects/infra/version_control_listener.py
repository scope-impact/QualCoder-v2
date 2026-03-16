"""Version Control Listener - Subscribes to mutations and triggers auto-commit with debouncing."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QTimer

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from pathlib import Path

    from src.contexts.projects.infra.git_repository_adapter import GitRepositoryAdapter
    from src.contexts.projects.infra.sqlite_diffable_adapter import (
        SqliteDiffableAdapter,
    )
    from src.shared.infra.event_bus import EventBus, Subscription

MUTATION_EVENTS: tuple[str, ...] = (
    # Coding
    "coding.code_created",
    "coding.code_updated",
    "coding.code_deleted",
    "coding.category_created",
    "coding.category_deleted",
    "coding.segment_coded",
    "coding.segment_uncoded",
    "coding.segment_memo_updated",
    # Sources
    "projects.source_added",
    "projects.source_removed",
    "projects.source_updated",
    # Cases
    "cases.case_created",
    "cases.case_updated",
    "cases.case_deleted",
    "cases.attribute_set",
    "cases.attribute_removed",
    "cases.source_linked",
    "cases.source_unlinked",
    # Folders
    "folders.folder_created",
    "folders.folder_deleted",
    "folders.source_moved",
)


class VersionControlListener:
    """Batches mutation events with debouncing and triggers auto-commit.

    All mutation events arrive on the Qt main thread (the unified qasync
    event loop).  The debounce timer fires on the main thread, then the
    heavy I/O (sqlite dump + git) is offloaded via ``asyncio.to_thread``
    so the UI stays responsive.
    """

    DEBOUNCE_MS = 500

    def __init__(
        self,
        event_bus: EventBus,
        diffable_adapter: SqliteDiffableAdapter,
        git_adapter: GitRepositoryAdapter,
        project_path: Path,
    ) -> None:
        self._event_bus = event_bus
        self._diffable_adapter = diffable_adapter
        self._git_adapter = git_adapter
        self._project_path = project_path
        self._pending_events: list[Any] = []
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(self.DEBOUNCE_MS)
        self._timer.timeout.connect(self._flush)
        self._subscriptions: list[Subscription] = []
        self._enabled: bool = False
        self._commit_in_progress: bool = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def pending_event_count(self) -> int:
        return len(self._pending_events)

    def enable(self) -> None:
        """Enable the listener and subscribe to mutation events."""
        if self._enabled:
            return
        self._enabled = True
        for event_type in MUTATION_EVENTS:
            subscription = self._event_bus.subscribe(event_type, self._on_mutation)
            self._subscriptions.append(subscription)
        logger.info(
            "VCS listener enabled: subscribed to %d mutation event types",
            len(MUTATION_EVENTS),
        )

    def disable(self) -> None:
        """Disable the listener and flush any pending events synchronously."""
        if not self._enabled:
            return
        self._enabled = False
        pending_count = len(self._pending_events)
        logger.info(
            "VCS listener disabling (pending_events=%d, flushing=%s)",
            pending_count,
            pending_count > 0,
        )

        self._timer.stop()

        if self._pending_events:
            # On disable (project close), flush synchronously so data is saved.
            self._flush_sync()

        for subscription in self._subscriptions:
            subscription.cancel()
        self._subscriptions.clear()
        logger.debug("VCS listener disabled, subscriptions cleared")

    def _on_mutation(self, event: Any) -> None:
        """Handle a mutation event - add to pending and restart timer."""
        if not self._enabled:
            return
        event_type = getattr(event, "event_type", type(event).__name__)
        self._pending_events.append(event)
        logger.debug(
            "VCS mutation received: %s (pending=%d, debounce=%dms)",
            event_type,
            len(self._pending_events),
            self.DEBOUNCE_MS,
        )
        self._timer.start()  # (re)starts the single-shot timer

    def _flush_sync(self) -> None:
        """Synchronous flush — used only during disable (project close)."""
        if not self._pending_events:
            return
        events_to_commit = tuple(self._pending_events)
        self._pending_events.clear()
        self._flush_sync_from(events_to_commit)

    def _flush_sync_from(self, events: tuple) -> None:
        """Run auto_commit synchronously on the current thread."""
        from src.contexts.projects.core.commandHandlers.auto_commit import auto_commit
        from src.contexts.projects.core.vcs_commands import AutoCommitCommand

        command = AutoCommitCommand(
            project_path=str(self._project_path),
            events=list(events),
        )
        result = auto_commit(
            command=command,
            diffable_adapter=self._diffable_adapter,
            git_adapter=self._git_adapter,
            event_bus=self._event_bus,
        )
        self._commit_in_progress = False
        if result.is_failure:
            logger.error(
                "VCS auto-commit failed: %s [%s]", result.error, result.error_code
            )
        else:
            logger.info("VCS auto-commit succeeded (%d events)", len(events))

    def _flush(self) -> None:
        """Flush pending events via auto_commit in a background thread.

        Uses ``asyncio.to_thread`` on the qasync event loop so the heavy
        I/O (sqlite dump, git add, git commit) doesn't block the UI.
        """
        if not self._pending_events:
            return
        if self._commit_in_progress:
            # Re-arm the timer so we retry after the current commit finishes.
            logger.debug("VCS flush: commit already in progress, re-arming timer")
            self._timer.start()
            return

        events_to_commit = tuple(self._pending_events)
        self._pending_events.clear()
        self._timer.stop()
        self._commit_in_progress = True

        logger.debug(
            "VCS debounce timer fired — flushing %d event(s) for auto-commit",
            len(events_to_commit),
        )

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # No running loop (tests without qasync) — fall back to synchronous.
            self._flush_sync_from(events_to_commit)
            return
        loop.create_task(self._commit_async(events_to_commit))

    async def _commit_async(self, events: tuple) -> None:
        """Run auto_commit off the main thread via asyncio.to_thread."""
        from src.contexts.projects.core.commandHandlers.auto_commit import auto_commit
        from src.contexts.projects.core.vcs_commands import AutoCommitCommand

        command = AutoCommitCommand(
            project_path=str(self._project_path),
            events=list(events),
        )

        try:
            result = await asyncio.to_thread(
                auto_commit,
                command=command,
                diffable_adapter=self._diffable_adapter,
                git_adapter=self._git_adapter,
                event_bus=self._event_bus,
            )
        except Exception:
            logger.exception("VCS auto-commit raised an exception")
            # Re-queue events so they aren't silently lost.
            self._pending_events.extend(events)
            self._timer.start()
            return
        finally:
            self._commit_in_progress = False

        if result.is_failure:
            logger.error(
                "VCS auto-commit failed: %s [%s]", result.error, result.error_code
            )
        else:
            logger.info("VCS auto-commit succeeded (%d events)", len(events))
