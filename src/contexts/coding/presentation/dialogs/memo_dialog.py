"""
Memo Dialog Components

Implements QC-007.08 Memo System:
- AC #1: File memo dialog
- AC #2: Code memo dialog
- AC #3: Segment memo dialog
- AC #6: Memo author and timestamp display
- AC #7: Edit existing memos
"""

from datetime import datetime
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from design_system import (
    RADIUS,
    SPACING,
    TYPOGRAPHY,
    BaseStyledDialog,
    ColorPalette,
    DialogConfig,
    get_colors,
)

# Import MemoListItem molecule
from src.shared.presentation.molecules.memo import MemoListItem


class MemoDialog(BaseStyledDialog):
    """
    Base memo dialog for editing memos.

    Provides a text editor with save/cancel buttons and optional metadata display.

    Signals:
        save_clicked(): Emitted when save button is clicked
        cancel_clicked(): Emitted when cancel button is clicked
        content_changed(str): Emitted when memo content changes
    """

    save_clicked = Signal()
    cancel_clicked = Signal()
    content_changed = Signal(str)

    def __init__(
        self,
        title: str = "Memo",
        content: str = "",
        author: str = "",
        timestamp: datetime | None = None,
        icon_name: str = "mdi6.note-text",
        colors: ColorPalette = None,
        parent=None,
    ):
        self._memo_content = content
        self._author = author
        self._timestamp = timestamp

        super().__init__(
            DialogConfig(
                title=title,
                icon_name=icon_name,
                action_text="Save",
                min_size=(400, 300),
            ),
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        c = self._colors
        body_layout.setContentsMargins(SPACING.lg, SPACING.md, SPACING.lg, SPACING.md)
        body_layout.setSpacing(SPACING.md)

        # Metadata display
        if self._author or self._timestamp:
            metadata_label = QLabel(self.get_metadata_text())
            metadata_label.setStyleSheet(f"""
                color: {c.text_secondary};
                font-size: {TYPOGRAPHY.text_xs}px;
            """)
            body_layout.addWidget(metadata_label)

        # Text editor
        self._editor = QTextEdit()
        self._editor.setPlainText(self._memo_content)
        self._editor.setStyleSheet(f"""
            QTextEdit {{
                background-color: {c.surface_light};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QTextEdit:focus {{
                border-color: {c.primary};
            }}
        """)
        self._editor.textChanged.connect(
            lambda: self.content_changed.emit(self._editor.toPlainText())
        )
        body_layout.addWidget(self._editor, 1)

    def _on_action_clicked(self):
        """Handle save button click."""
        self.save_clicked.emit()
        self.accept()

    def reject(self):
        """Handle cancel."""
        self.cancel_clicked.emit()
        super().reject()

    def get_content(self) -> str:
        """Get the current memo content."""
        return self._editor.toPlainText()

    def set_content(self, content: str):
        """Set the memo content."""
        self._editor.setPlainText(content)

    def get_metadata_text(self) -> str:
        """Get formatted metadata text."""
        parts = []
        if self._author:
            parts.append(f"Author: {self._author}")
        if self._timestamp:
            parts.append(f"Last modified: {self._timestamp.strftime('%Y-%m-%d %H:%M')}")
        return " | ".join(parts) if parts else ""

    def get_title(self) -> str:
        """Get the dialog title."""
        return self._config.title


class FileMemoDialog(MemoDialog):
    """
    Memo dialog for file-level memos.

    Displays file icon and name in header.
    """

    def __init__(
        self,
        filename: str,
        content: str = "",
        author: str = "",
        timestamp: datetime | None = None,
        colors: ColorPalette = None,
        parent=None,
    ):
        self._filename = filename
        super().__init__(
            title=f"File Memo: {filename}",
            content=content,
            author=author,
            timestamp=timestamp,
            icon_name="mdi6.file-document",
            colors=colors,
            parent=parent,
        )

    def get_title(self) -> str:
        """Get the dialog title including filename."""
        return f"File Memo: {self._filename}"


class CodeMemoDialog(MemoDialog):
    """
    Memo dialog for code-level memos.

    Displays code color indicator and name in header.
    """

    def __init__(
        self,
        code_name: str,
        code_color: str = "#808080",
        content: str = "",
        author: str = "",
        timestamp: datetime | None = None,
        colors: ColorPalette = None,
        parent=None,
    ):
        self._code_name = code_name
        self._code_color = code_color
        super().__init__(
            title=f"Code Memo: {code_name}",
            content=content,
            author=author,
            timestamp=timestamp,
            icon_name="mdi6.label",
            colors=colors,
            parent=parent,
        )

    def _on_header_built(self, header_layout: QHBoxLayout) -> None:
        """Inject color indicator before the icon in the header."""
        # Insert color indicator at position 0, before the icon
        color_indicator = QFrame()
        color_indicator.setFixedSize(20, 20)
        color_indicator.setStyleSheet(f"""
            QFrame {{
                background-color: {self._code_color};
                border-radius: {RADIUS.sm}px;
            }}
        """)
        header_layout.insertWidget(0, color_indicator)


class SegmentMemoDialog(MemoDialog):
    """
    Memo dialog for coded segment memos.

    Shows preview of the coded text segment.
    """

    def __init__(
        self,
        segment_text: str,
        code_name: str,
        code_color: str = "#808080",
        content: str = "",
        author: str = "",
        timestamp: datetime | None = None,
        colors: ColorPalette = None,
        parent=None,
    ):
        self._segment_text = segment_text
        self._code_name = code_name
        self._code_color = code_color
        super().__init__(
            title=f"Segment Memo: {code_name}",
            content=content,
            author=author,
            timestamp=timestamp,
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        c = self._colors
        body_layout.setContentsMargins(SPACING.lg, SPACING.md, SPACING.lg, SPACING.md)
        body_layout.setSpacing(SPACING.md)

        # Segment preview
        preview_label = QLabel("Coded Text:")
        preview_label.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_xs}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(preview_label)

        self._segment_preview = QLabel(self._truncate_text(self._segment_text, 200))
        self._segment_preview.setWordWrap(True)
        self._segment_preview.setStyleSheet(f"""
            QLabel {{
                background-color: {self._code_color}40;
                color: {c.text_primary};
                border-left: 3px solid {self._code_color};
                padding: {SPACING.sm}px;
                font-size: {TYPOGRAPHY.text_sm}px;
                font-style: italic;
            }}
        """)
        body_layout.addWidget(self._segment_preview)

        # Metadata display
        if self._author or self._timestamp:
            metadata_label = QLabel(self.get_metadata_text())
            metadata_label.setStyleSheet(f"""
                color: {c.text_secondary};
                font-size: {TYPOGRAPHY.text_xs}px;
            """)
            body_layout.addWidget(metadata_label)

        # Memo label
        memo_label = QLabel("Memo:")
        memo_label.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_xs}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(memo_label)

        # Text editor
        self._editor = QTextEdit()
        self._editor.setPlainText(self._memo_content)
        self._editor.setStyleSheet(f"""
            QTextEdit {{
                background-color: {c.surface_light};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QTextEdit:focus {{
                border-color: {c.primary};
            }}
        """)
        self._editor.textChanged.connect(
            lambda: self.content_changed.emit(self._editor.toPlainText())
        )
        body_layout.addWidget(self._editor, 1)

    def _truncate_text(self, text: str, max_length: int) -> str:
        """Truncate text with ellipsis if too long."""
        if len(text) <= max_length:
            return text
        return text[: max_length - 3] + "..."

    def get_segment_preview(self) -> str:
        """Get the segment text preview."""
        return self._segment_text


class MemosPanel(QFrame):
    """
    Panel showing all memos with filtering capability.

    Implements AC #5: View all memos panel.

    Signals:
        memo_clicked(dict): Emitted when a memo item is clicked
    """

    memo_clicked = Signal(dict)

    def __init__(self, colors: ColorPalette = None, parent=None):
        super().__init__(parent)
        self._colors = colors or get_colors()
        self._memos: list[dict[str, Any]] = []
        self._memo_items: list[MemoListItem] = []
        self._current_filter: str = ""

        self._setup_ui()

    def _setup_ui(self):
        """Build the panel UI."""
        self.setStyleSheet(f"""
            MemosPanel {{
                background-color: {self._colors.background};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header with filter
        header = QFrame()
        header.setStyleSheet(f"""
            QFrame {{
                background-color: {self._colors.surface};
                border-bottom: 1px solid {self._colors.border};
            }}
        """)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(SPACING.md, SPACING.sm, SPACING.md, SPACING.sm)

        title = QLabel("All Memos")
        title.setStyleSheet(f"""
            color: {self._colors.text_primary};
            font-size: {TYPOGRAPHY.text_lg}px;
            font-weight: {TYPOGRAPHY.weight_semibold};
        """)
        header_layout.addWidget(title)
        header_layout.addStretch()

        # Filter buttons
        filter_types = [
            ("All", ""),
            ("Files", "file"),
            ("Codes", "code"),
            ("Segments", "segment"),
        ]
        for label, filter_type in filter_types:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(filter_type == "")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {self._colors.text_secondary};
                    border: none;
                    padding: {SPACING.xs}px {SPACING.sm}px;
                    font-size: {TYPOGRAPHY.text_xs}px;
                }}
                QPushButton:hover {{
                    color: {self._colors.text_primary};
                }}
                QPushButton:checked {{
                    color: {self._colors.primary};
                    font-weight: {TYPOGRAPHY.weight_medium};
                }}
            """)
            btn.clicked.connect(lambda _checked, ft=filter_type: self.set_filter(ft))
            header_layout.addWidget(btn)

        layout.addWidget(header)

        # Scrollable memo list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: {self._colors.background};
            }}
        """)

        self._list_container = QWidget()
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(
            SPACING.md, SPACING.md, SPACING.md, SPACING.md
        )
        self._list_layout.setSpacing(SPACING.sm)
        self._list_layout.addStretch()

        scroll.setWidget(self._list_container)
        layout.addWidget(scroll, 1)

    def set_memos(self, memos: list[dict[str, Any]]):
        """Set the list of memos to display."""
        self._memos = memos

        # Clear existing items
        for item in self._memo_items:
            self._list_layout.removeWidget(item)
            item.deleteLater()
        self._memo_items.clear()

        # Add new items
        for memo in memos:
            item = MemoListItem(memo, colors=self._colors)
            item.clicked.connect(self.memo_clicked.emit)
            self._memo_items.append(item)
            # Insert before the stretch
            self._list_layout.insertWidget(self._list_layout.count() - 1, item)

        # Apply current filter
        self._apply_filter()

    def set_filter(self, filter_type: str):
        """Filter memos by type."""
        self._current_filter = filter_type
        self._apply_filter()

    def _apply_filter(self):
        """Apply the current filter to memo items."""
        for item in self._memo_items:
            if not self._current_filter or item.get_type() == self._current_filter:
                item.set_visible_state(True)
            else:
                item.set_visible_state(False)

    def get_memo_count(self) -> int:
        """Get total number of memos."""
        return len(self._memos)

    def get_visible_memo_count(self) -> int:
        """Get number of currently visible memos."""
        return sum(1 for item in self._memo_items if item.is_visible_state())
