"""
Create Category Dialog

Dialog for creating a new code category.

Implements QC-028.02 Organize Codes into Categories:
- AC #1: Enter category name
- AC #2: Select parent category (optional)
- AC #3: Add description/memo (optional)
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QLineEdit,
    QTextEdit,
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


class CreateCategoryDialog(BaseStyledDialog):
    """
    Dialog for creating a new code category.

    Provides input for category name, parent selection, and optional memo.

    Signals:
        category_created(str, int | None, str): Emitted when category is created
            (name, parent_id, memo)
    """

    category_created = Signal(str, object, str)  # name, parent_id (int|None), memo

    def __init__(
        self,
        existing_categories: list[dict] | None = None,
        colors: ColorPalette = None,
        parent=None,
    ):
        """
        Initialize the dialog.

        Args:
            existing_categories: List of existing categories for parent selection.
                Each dict should have 'id' and 'name' keys.
            colors: Color palette for styling
            parent: Parent widget
        """
        self._categories = existing_categories or []

        super().__init__(
            DialogConfig(
                title="Create New Category",
                icon_name="mdi6.folder-plus-outline",
                action_text="Create Category",
                action_initially_enabled=False,
                min_size=(400, 320),
                max_size=(500, 450),
            ),
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        c = self._colors

        # Category name input
        name_label = QLabel("Category Name")
        name_label.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(name_label)

        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("Enter category name...")
        self._name_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {c.surface_light};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_base}px;
            }}
            QLineEdit:focus {{
                border-color: {c.primary};
            }}
        """)
        self._name_input.textChanged.connect(self._validate)
        body_layout.addWidget(self._name_input)

        # Parent category selection
        parent_label = QLabel("Parent Category (optional)")
        parent_label.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(parent_label)

        self._parent_combo = QComboBox()
        self._parent_combo.addItem("None (Top Level)", None)
        for cat in self._categories:
            self._parent_combo.addItem(cat["name"], cat["id"])
        self._parent_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {c.surface_light};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QComboBox:focus {{
                border-color: {c.primary};
            }}
            QComboBox::drop-down {{
                border: none;
            }}
        """)
        body_layout.addWidget(self._parent_combo)

        # Memo input (optional)
        memo_label = QLabel("Description (optional)")
        memo_label.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(memo_label)

        self._memo_input = QTextEdit()
        self._memo_input.setPlaceholderText("Add a description for this category...")
        self._memo_input.setMaximumHeight(80)
        self._memo_input.setStyleSheet(f"""
            QTextEdit {{
                background-color: {c.surface_light};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QTextEdit:focus {{
                border-color: {c.primary};
            }}
        """)
        body_layout.addWidget(self._memo_input)

    def _validate(self):
        """Validate inputs and enable/disable create button."""
        name = self._name_input.text().strip()
        self.set_action_enabled(len(name) > 0)

    def _on_action_clicked(self):
        """Handle create button click."""
        name = self._name_input.text().strip()
        parent_id = self._parent_combo.currentData()
        memo = self._memo_input.toPlainText().strip()

        if name:
            self.category_created.emit(name, parent_id, memo)
            self.accept()

    # =========================================================================
    # Public API for black-box testing
    # =========================================================================

    def get_category_name(self) -> str:
        """Get the entered category name."""
        return self._name_input.text().strip()

    def set_category_name(self, name: str) -> None:
        """Set the category name."""
        self._name_input.setText(name)
        self._validate()

    def get_parent_id(self) -> int | None:
        """Get the selected parent category ID."""
        return self._parent_combo.currentData()

    def set_parent_id(self, parent_id: int | None) -> None:
        """Set the parent category by ID."""
        for i in range(self._parent_combo.count()):
            if self._parent_combo.itemData(i) == parent_id:
                self._parent_combo.setCurrentIndex(i)
                return

    def get_category_memo(self) -> str:
        """Get the entered memo."""
        return self._memo_input.toPlainText().strip()

    def set_category_memo(self, memo: str) -> None:
        """Set the memo text."""
        self._memo_input.setPlainText(memo)

    def get_parent_options_count(self) -> int:
        """Get the number of parent category options."""
        return self._parent_combo.count()
