"""
Delete Code Dialog

Confirmation dialog for deleting a code from the codebook.

Implements QC-028.06 Delete Codes:
- AC #1: Show confirmation with code details
- AC #2: Option to delete associated segments
- AC #3: Warn about segment count
"""

from __future__ import annotations

from PySide6.QtCore import Signal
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
)


class DeleteCodeDialog(BaseStyledDialog):
    """
    Confirmation dialog for deleting a code.

    Shows code details and offers option to delete associated segments.

    Signals:
        delete_confirmed(int, bool): Emitted when deletion is confirmed
            (code_id, delete_segments)
    """

    delete_confirmed = Signal(int, bool)  # code_id, delete_segments

    def __init__(
        self,
        code_id: int,
        code_name: str,
        code_color: str,
        segment_count: int,
        colors: ColorPalette = None,
        parent=None,
    ):
        """
        Initialize the dialog.

        Args:
            code_id: ID of the code to delete
            code_name: Name of the code
            code_color: Hex color of the code
            segment_count: Number of segments using this code
            colors: Color palette for styling
            parent: Parent widget
        """
        self._code_id = code_id
        self._code_name = code_name
        self._code_color = code_color
        self._segment_count = segment_count

        super().__init__(
            DialogConfig(
                title="Delete Code",
                icon_name="mdi6.delete-outline",
                action_text="Delete Code",
                variant="destructive",
                min_size=(400, 280),
                max_size=(500, 400),
            ),
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        c = self._colors

        # Warning message
        warning_label = QLabel(
            f"Are you sure you want to delete the code <b>{self._code_name}</b>?"
        )
        warning_label.setWordWrap(True)
        warning_label.setStyleSheet(f"""
            color: {c.text_primary};
            font-size: {TYPOGRAPHY.text_base}px;
        """)
        body_layout.addWidget(warning_label)

        # Code preview
        preview_frame = QFrame()
        preview_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {c.surface_light};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
            }}
        """)
        preview_layout = QHBoxLayout(preview_frame)
        preview_layout.setContentsMargins(
            SPACING.md, SPACING.md, SPACING.md, SPACING.md
        )

        # Color swatch
        swatch = QFrame()
        swatch.setFixedSize(24, 24)
        swatch.setStyleSheet(f"""
            QFrame {{
                background-color: {self._code_color};
                border-radius: {RADIUS.sm}px;
            }}
        """)
        preview_layout.addWidget(swatch)

        # Code name
        name_label = QLabel(self._code_name)
        name_label.setStyleSheet(f"""
            color: {c.text_primary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        preview_layout.addWidget(name_label, 1)

        body_layout.addWidget(preview_frame)

        # Segment warning
        if self._segment_count > 0:
            warning_box = QFrame()
            warning_box.setStyleSheet(f"""
                QFrame {{
                    background-color: {c.warning}15;
                    border: 1px solid {c.warning};
                    border-radius: {RADIUS.md}px;
                }}
            """)
            warning_box_layout = QVBoxLayout(warning_box)
            warning_box_layout.setContentsMargins(
                SPACING.md, SPACING.md, SPACING.md, SPACING.md
            )

            segment_warning = QLabel(
                f"⚠️ This code has <b>{self._segment_count}</b> "
                f"segment{'s' if self._segment_count != 1 else ''} attached."
            )
            segment_warning.setWordWrap(True)
            segment_warning.setStyleSheet(f"""
                color: {c.warning};
                font-size: {TYPOGRAPHY.text_sm}px;
            """)
            warning_box_layout.addWidget(segment_warning)

            # Delete segments checkbox
            self._delete_segments_checkbox = QCheckBox("Also delete all segments")
            self._delete_segments_checkbox.setStyleSheet(f"""
                QCheckBox {{
                    color: {c.text_secondary};
                    font-size: {TYPOGRAPHY.text_sm}px;
                }}
                QCheckBox::indicator {{
                    width: 16px;
                    height: 16px;
                }}
            """)
            warning_box_layout.addWidget(self._delete_segments_checkbox)

            body_layout.addWidget(warning_box)
        else:
            self._delete_segments_checkbox = None
            no_segments = QLabel("This code has no segments attached.")
            no_segments.setStyleSheet(f"""
                color: {c.text_secondary};
                font-size: {TYPOGRAPHY.text_sm}px;
            """)
            body_layout.addWidget(no_segments)

        body_layout.addStretch()

    def _on_action_clicked(self):
        """Handle delete button click."""
        delete_segments = (
            self._delete_segments_checkbox.isChecked()
            if self._delete_segments_checkbox
            else False
        )
        self.delete_confirmed.emit(self._code_id, delete_segments)
        self.accept()

    # =========================================================================
    # Public API for black-box testing
    # =========================================================================

    def get_code_id(self) -> int:
        """Get the ID of the code being deleted."""
        return self._code_id

    def get_code_name(self) -> str:
        """Get the name of the code being deleted."""
        return self._code_name

    def get_segment_count(self) -> int:
        """Get the segment count displayed in the dialog."""
        return self._segment_count

    def is_delete_segments_checked(self) -> bool:
        """Check if the 'delete segments' checkbox is checked."""
        if self._delete_segments_checkbox:
            return self._delete_segments_checkbox.isChecked()
        return False

    def set_delete_segments(self, checked: bool) -> None:
        """Set the 'delete segments' checkbox state."""
        if self._delete_segments_checkbox:
            self._delete_segments_checkbox.setChecked(checked)

    def confirm_delete(self) -> None:
        """
        Programmatically confirm deletion.

        BLACK-BOX API: Triggers deletion as if user clicked the delete button.
        """
        self._on_action_clicked()

    def has_segment_warning(self) -> bool:
        """Check if the dialog shows a segment warning."""
        return self._delete_segments_checkbox is not None
