"""
Folder Dialog - Create and Rename Folders.

Implements QC-027.05 AC #1 (create folders) and AC #3 (rename folders).

Usage:
    dialog = FolderDialog(parent)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        folder_name = dialog.folder_name
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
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

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class FolderFormData:
    """Data from the folder dialog form."""

    name: str


class FolderDialog(BaseStyledDialog):
    """
    Dialog for creating a folder.

    Args:
        parent: Parent widget
        existing_name: Pre-fill name for rename operations
        title: Dialog title (default: "Create Folder")
        colors: Color palette to use
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        existing_name: str = "",
        title: str = "Create Folder",
        colors: ColorPalette | None = None,
        header_icon: str = "mdi6.folder-plus",
        action_text: str = "Create",
    ) -> None:
        self._existing_name = existing_name
        self._folder_name = ""

        super().__init__(
            DialogConfig(
                title=title,
                icon_name=header_icon,
                action_text=action_text,
                action_initially_enabled=False,
                min_size=(380, 220),
                max_size=(480, 300),
            ),
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        c = self._colors

        # Folder name input
        name_label = QLabel("Folder Name")
        name_label.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(name_label)

        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("Enter folder name...")
        self._name_input.setText(self._existing_name)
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
        self._name_input.textChanged.connect(self._validate_input)
        body_layout.addWidget(self._name_input)

        # Error label
        self._error_label = QLabel()
        self._error_label.setStyleSheet(f"""
            color: {c.error};
            font-size: {TYPOGRAPHY.text_sm}px;
        """)
        self._error_label.setVisible(False)
        body_layout.addWidget(self._error_label)

        # Initial validation
        self._validate_input()

    def _validate_input(self) -> None:
        """Validate the folder name input."""
        name = self._name_input.text().strip()

        if not name:
            self.set_action_enabled(False)
            self._error_label.setVisible(False)
        elif "/" in name or "\\" in name:
            self.set_action_enabled(False)
            self._error_label.setText("Folder name cannot contain / or \\")
            self._error_label.setVisible(True)
        else:
            self.set_action_enabled(True)
            self._error_label.setVisible(False)

    def _on_action_clicked(self) -> None:
        """Handle accept action."""
        self._folder_name = self._name_input.text().strip()
        self.accept()

    @property
    def folder_name(self) -> str:
        """Get the entered folder name."""
        return self._folder_name

    @property
    def form_data(self) -> FolderFormData:
        """Get the form data as a frozen dataclass."""
        return FolderFormData(name=self._folder_name)


class RenameFolderDialog(FolderDialog):
    """
    Convenience subclass for renaming a folder.

    Pre-configures the dialog for rename operations.
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        existing_name: str = "",
        colors: ColorPalette | None = None,
    ) -> None:
        super().__init__(
            parent=parent,
            existing_name=existing_name,
            title="Rename Folder",
            colors=colors,
            header_icon="mdi6.folder-edit",
            action_text="Rename",
        )
