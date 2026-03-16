"""
Delete Source Confirmation Dialog

Implements QC-027.07 Delete Source:
- AC #2: Warn about losing coded segments
- AC #3: Confirm deletion intent
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

from design_system import (
    RADIUS,
    SPACING,
    TYPOGRAPHY,
    BaseStyledDialog,
    ColorPalette,
    DialogConfig,
    Icon,
)


@dataclass(frozen=True)
class DeleteSourceInfo:
    """Information about source to be deleted."""

    id: str
    name: str
    source_type: str
    code_count: int


class DeleteSourceDialog(BaseStyledDialog):
    """
    Confirmation dialog for deleting sources.

    Shows warning about coded segments that will be lost.

    Signals:
        delete_confirmed(list[str]): Emitted with source IDs when deletion is confirmed
        cancel_clicked(): Emitted when dialog is cancelled
    """

    delete_confirmed = Signal(list)  # list of source IDs
    cancel_clicked = Signal()

    def __init__(
        self,
        sources: list[DeleteSourceInfo],
        colors: ColorPalette | None = None,
        parent=None,
    ):
        self._sources = sources
        count = len(sources)
        title = f"Delete {count} source{'s' if count != 1 else ''}?"

        super().__init__(
            DialogConfig(
                title=title,
                icon_name="mdi6.alert-circle",
                icon_size=32,
                action_text="Delete",
                variant="destructive",
                action_initially_enabled=False,
                min_size=(450, 300),
            ),
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        body_layout.setSpacing(SPACING.md)

        # Warning message
        self._setup_warning(body_layout)

        # Source list
        self._setup_source_list(body_layout)

        # Confirmation checkbox
        self._setup_confirmation(body_layout)

    def _setup_warning(self, parent_layout: QVBoxLayout):
        """Create warning message about coded segments (AC #2)."""
        c = self._colors
        total_codes = sum(s.code_count for s in self._sources)

        if total_codes > 0:
            warning_frame = QFrame()
            warning_frame.setStyleSheet(f"""
                QFrame {{
                    background-color: {c.warning}15;
                    border: 1px solid {c.warning}50;
                    border-radius: {RADIUS.md}px;
                }}
            """)

            warning_layout = QHBoxLayout(warning_frame)
            warning_layout.setContentsMargins(
                SPACING.md, SPACING.sm, SPACING.md, SPACING.sm
            )

            icon = Icon("mdi6.alert", size=20, color=c.warning)

            text = QLabel(
                f"Warning: This will permanently delete {total_codes} coded segment{'s' if total_codes != 1 else ''}."
            )
            text.setWordWrap(True)
            text.setStyleSheet(f"""
                QLabel {{
                    color: {c.text_primary};
                    font-size: {TYPOGRAPHY.text_sm}px;
                }}
            """)

            warning_layout.addWidget(icon)
            warning_layout.addSpacing(SPACING.sm)
            warning_layout.addWidget(text, 1)

            parent_layout.addWidget(warning_frame)

    def _setup_source_list(self, parent_layout: QVBoxLayout):
        """Create list of sources to be deleted."""
        c = self._colors

        label = QLabel("The following sources will be deleted:")
        label.setStyleSheet(f"""
            QLabel {{
                color: {c.text_secondary};
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
        """)
        parent_layout.addWidget(label)

        list_frame = QFrame()
        list_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {c.surface_light};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
            }}
        """)

        list_layout = QVBoxLayout(list_frame)
        list_layout.setContentsMargins(SPACING.sm, SPACING.sm, SPACING.sm, SPACING.sm)
        list_layout.setSpacing(4)

        # Show up to 5 sources, then summarize
        display_sources = self._sources[:5]
        for source in display_sources:
            row = self._create_source_row(source)
            list_layout.addWidget(row)

        if len(self._sources) > 5:
            more_label = QLabel(f"... and {len(self._sources) - 5} more")
            more_label.setStyleSheet(f"""
                QLabel {{
                    color: {c.text_secondary};
                    font-size: {TYPOGRAPHY.text_xs}px;
                    padding: 4px 8px;
                }}
            """)
            list_layout.addWidget(more_label)

        parent_layout.addWidget(list_frame)

    def _create_source_row(self, source: DeleteSourceInfo) -> QFrame:
        """Create a row showing source info."""
        c = self._colors
        row = QFrame()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(SPACING.sm, 4, SPACING.sm, 4)
        row_layout.setSpacing(SPACING.sm)

        # Type icon
        icon_name = self._get_type_icon(source.source_type)
        icon_color = self._get_type_color(source.source_type)
        icon = Icon(icon_name, size=16, color=icon_color)
        row_layout.addWidget(icon)

        # Name
        name = QLabel(source.name)
        name.setStyleSheet(f"""
            QLabel {{
                color: {c.text_primary};
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
        """)
        row_layout.addWidget(name, 1)

        # Code count badge
        if source.code_count > 0:
            badge = QLabel(f"{source.code_count} codes")
            badge.setStyleSheet(f"""
                QLabel {{
                    background-color: {c.warning}20;
                    color: {c.warning};
                    padding: 2px 6px;
                    border-radius: {RADIUS.sm}px;
                    font-size: {TYPOGRAPHY.text_xs}px;
                }}
            """)
            row_layout.addWidget(badge)

        return row

    def _setup_confirmation(self, parent_layout: QVBoxLayout):
        """Create confirmation checkbox."""
        c = self._colors
        self._confirm_checkbox = QCheckBox("I understand this action cannot be undone")
        self._confirm_checkbox.setStyleSheet(f"""
            QCheckBox {{
                color: {c.text_primary};
                font-size: {TYPOGRAPHY.text_sm}px;
                spacing: {SPACING.sm}px;
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
            }}
        """)
        self._confirm_checkbox.stateChanged.connect(self._on_confirm_changed)

        parent_layout.addWidget(self._confirm_checkbox)

    def _on_confirm_changed(self, state: int):
        """Handle confirmation checkbox change."""
        self.set_action_enabled(state == Qt.CheckState.Checked.value)

    def _on_action_clicked(self):
        """Handle delete button click."""
        source_ids = [s.id for s in self._sources]
        self.delete_confirmed.emit(source_ids)
        self.accept()

    def reject(self):
        """Handle cancel."""
        self.cancel_clicked.emit()
        super().reject()

    def _get_type_icon(self, source_type: str) -> str:
        """Get icon name for source type."""
        icons = {
            "text": "mdi6.file-document-outline",
            "audio": "mdi6.file-music-outline",
            "video": "mdi6.file-video-outline",
            "image": "mdi6.file-image-outline",
            "pdf": "mdi6.file-pdf-box",
        }
        return icons.get(source_type, "mdi6.file-outline")

    def _get_type_color(self, source_type: str) -> str:
        """Get color for source type."""
        c = self._colors
        colors = {
            "text": c.file_text,
            "audio": c.file_audio,
            "video": c.file_video,
            "image": c.file_image,
            "pdf": c.file_pdf,
        }
        return colors.get(source_type, c.text_secondary)
