"""
Project Dialog Components

Implements QC-026 Open & Navigate Project:
- AC #1: Researcher can open an existing project file
- AC #2: Researcher can create a new project
"""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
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


class OpenProjectDialog(BaseStyledDialog):
    """
    Dialog for opening an existing project.

    Provides:
    - Recent projects list (clickable)
    - Browse button for file system navigation

    Signals:
        project_selected(str): Emitted when a project path is selected
        cancel_clicked(): Emitted when cancel button is clicked
    """

    project_selected = Signal(str)
    cancel_clicked = Signal()

    def __init__(
        self,
        recent_projects: list[dict] | None = None,
        colors: ColorPalette = None,
        parent=None,
    ):
        """
        Initialize the dialog.

        Args:
            recent_projects: List of recent project dicts with keys:
                - name: Project name
                - path: Project path
                - last_opened: Optional datetime string
            colors: Color palette to use
            parent: Parent widget
        """
        self._recent_projects = recent_projects or []
        self._selected_path: str = ""

        super().__init__(
            DialogConfig(
                title="Open Project",
                icon_name="mdi6.folder-open",
                icon_size=24,
                action_text="Open",
                action_initially_enabled=False,
                min_size=(500, 400),
            ),
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        c = self._colors
        body_layout.setContentsMargins(SPACING.lg, SPACING.md, SPACING.lg, SPACING.md)
        body_layout.setSpacing(SPACING.md)

        # Recent projects section
        if self._recent_projects:
            recent_label = QLabel("Recent Projects")
            recent_label.setStyleSheet(f"""
                color: {c.text_primary};
                font-size: {TYPOGRAPHY.text_sm}px;
                font-weight: {TYPOGRAPHY.weight_medium};
            """)
            body_layout.addWidget(recent_label)

            self._recent_list = QListWidget()
            self._recent_list.setStyleSheet(f"""
                QListWidget {{
                    background-color: {c.surface_light};
                    color: {c.text_primary};
                    border: 1px solid {c.border};
                    border-radius: {RADIUS.md}px;
                    padding: {SPACING.sm}px;
                }}
                QListWidget::item {{
                    padding: {SPACING.sm}px;
                    border-radius: {RADIUS.sm}px;
                }}
                QListWidget::item:selected {{
                    background-color: {c.primary};
                    color: {c.primary_foreground};
                }}
                QListWidget::item:hover {{
                    background-color: {c.surface};
                }}
            """)
            self._recent_list.itemDoubleClicked.connect(self._on_recent_double_clicked)
            self._recent_list.itemClicked.connect(self._on_recent_clicked)

            for project in self._recent_projects:
                item = QListWidgetItem(f"{project.get('name', 'Unknown')}")
                item.setToolTip(project.get("path", ""))
                item.setData(Qt.ItemDataRole.UserRole, project.get("path", ""))
                self._recent_list.addItem(item)

            body_layout.addWidget(self._recent_list, 1)
        else:
            # No recent projects message
            empty_label = QLabel("No recent projects")
            empty_label.setStyleSheet(f"""
                color: {c.text_secondary};
                font-size: {TYPOGRAPHY.text_sm}px;
            """)
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            body_layout.addWidget(empty_label, 1)

        # Browse section
        browse_frame = QFrame()
        browse_layout = QHBoxLayout(browse_frame)
        browse_layout.setContentsMargins(0, SPACING.md, 0, 0)

        browse_label = QLabel("Or browse for project file:")
        browse_label.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_sm}px;
        """)
        browse_layout.addWidget(browse_label)
        browse_layout.addStretch()

        self._browse_btn = QPushButton("Browse...")
        self._browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._browse_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.surface};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QPushButton:hover {{
                background-color: {c.surface_light};
            }}
        """)
        self._browse_btn.clicked.connect(self._on_browse_clicked)
        browse_layout.addWidget(self._browse_btn)

        body_layout.addWidget(browse_frame)

    def _on_recent_clicked(self, item: QListWidgetItem):
        """Handle recent project item click."""
        self._selected_path = item.data(Qt.ItemDataRole.UserRole) or ""
        self.set_action_enabled(bool(self._selected_path))

    def _on_recent_double_clicked(self, item: QListWidgetItem):
        """Handle recent project item double-click."""
        self._selected_path = item.data(Qt.ItemDataRole.UserRole) or ""
        if self._selected_path:
            self._on_action_clicked()

    def _on_browse_clicked(self):
        """Handle browse button click."""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open QualCoder Project",
            "",
            "QualCoder Projects (*.qda);;All Files (*)",
        )
        if path:
            self._selected_path = path
            self.set_action_enabled(True)
            # Clear list selection
            if hasattr(self, "_recent_list"):
                self._recent_list.clearSelection()

    def _on_action_clicked(self):
        """Handle open button click."""
        if self._selected_path:
            self.project_selected.emit(self._selected_path)
            self.accept()

    def reject(self):
        """Handle cancel."""
        self.cancel_clicked.emit()
        super().reject()

    def get_selected_path(self) -> str:
        """Get the selected project path."""
        return self._selected_path


class CreateProjectDialog(BaseStyledDialog):
    """
    Dialog for creating a new project.

    Provides:
    - Project name input
    - Location selection (directory + filename)

    Signals:
        project_created(str, str): Emitted with (name, path) when create is clicked
        cancel_clicked(): Emitted when cancel button is clicked
    """

    project_created = Signal(str, str)  # name, path
    cancel_clicked = Signal()

    def __init__(
        self,
        default_directory: str = "",
        colors: ColorPalette = None,
        parent=None,
    ):
        """
        Initialize the dialog.

        Args:
            default_directory: Default directory for project location
            colors: Color palette to use
            parent: Parent widget
        """
        self._default_directory = default_directory or str(Path.home())

        super().__init__(
            DialogConfig(
                title="Create New Project",
                icon_name="mdi6.folder-plus",
                icon_size=24,
                action_text="Create",
                action_initially_enabled=False,
                min_size=(500, 280),
            ),
            colors=colors,
            parent=parent,
        )

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        c = self._colors

        # Project name input
        name_label = QLabel("Project Name")
        name_label.setStyleSheet(f"""
            color: {c.text_primary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(name_label)

        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("Enter project name...")
        self._name_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {c.surface_light};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QLineEdit:focus {{
                border-color: {c.primary};
            }}
            QLineEdit::placeholder {{
                color: {c.text_secondary};
            }}
        """)
        self._name_input.textChanged.connect(self._on_name_changed)
        body_layout.addWidget(self._name_input)

        # Location input
        location_label = QLabel("Location")
        location_label.setStyleSheet(f"""
            color: {c.text_primary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        body_layout.addWidget(location_label)

        location_frame = QFrame()
        location_layout = QHBoxLayout(location_frame)
        location_layout.setContentsMargins(0, 0, 0, 0)
        location_layout.setSpacing(SPACING.sm)

        self._location_input = QLineEdit()
        self._location_input.setText(self._default_directory)
        self._location_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {c.surface_light};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QLineEdit:focus {{
                border-color: {c.primary};
            }}
        """)
        self._location_input.textChanged.connect(self._on_location_changed)
        location_layout.addWidget(self._location_input, 1)

        self._location_btn = QPushButton("Browse...")
        self._location_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._location_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.surface};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px {SPACING.md}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QPushButton:hover {{
                background-color: {c.surface_light};
            }}
        """)
        self._location_btn.clicked.connect(self._on_browse_clicked)
        location_layout.addWidget(self._location_btn)

        body_layout.addWidget(location_frame)

        # Preview of full path
        self._path_preview = QLabel("")
        self._path_preview.setStyleSheet(f"""
            color: {c.text_secondary};
            font-size: {TYPOGRAPHY.text_xs}px;
        """)
        self._path_preview.setWordWrap(True)
        body_layout.addWidget(self._path_preview)

        body_layout.addStretch()

        # Update preview
        self._update_path_preview()

    def _on_name_changed(self, _text: str):
        """Handle project name change."""
        self._update_path_preview()
        self._update_create_button()

    def _on_location_changed(self, _text: str):
        """Handle location change."""
        self._update_path_preview()
        self._update_create_button()

    def _on_browse_clicked(self):
        """Handle browse button click."""
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select Project Location",
            self._location_input.text() or self._default_directory,
        )
        if directory:
            self._location_input.setText(directory)

    @staticmethod
    def _sanitize_name(name: str) -> str:
        """Sanitize a project name into a safe filename stem."""
        safe = "".join(c for c in name if c.isalnum() or c in " _-")
        return safe.strip().replace(" ", "_")

    def _update_path_preview(self):
        """Update the path preview label."""
        name = self._name_input.text().strip()
        location = self._location_input.text().strip()

        if name and location:
            safe_name = self._sanitize_name(name)
            if safe_name:
                full_path = Path(location) / f"{safe_name}.qda"
                self._path_preview.setText(f"Project will be created at: {full_path}")
            else:
                self._path_preview.setText("")
        else:
            self._path_preview.setText("")

    def _update_create_button(self):
        """Update the create button enabled state."""
        name = self._name_input.text().strip()
        location = self._location_input.text().strip()
        location_exists = Path(location).exists() if location else False
        self.set_action_enabled(bool(name) and location_exists)

    def _on_action_clicked(self):
        """Handle create button click."""
        name = self._name_input.text().strip()
        location = self._location_input.text().strip()

        if name and location:
            safe_name = self._sanitize_name(name)
            full_path = str(Path(location) / f"{safe_name}.qda")
            self.project_created.emit(name, full_path)
            self.accept()

    def reject(self):
        """Handle cancel."""
        self.cancel_clicked.emit()
        super().reject()

    def get_project_name(self) -> str:
        """Get the entered project name."""
        return self._name_input.text().strip()

    def get_project_path(self) -> str:
        """Get the full project path."""
        name = self._name_input.text().strip()
        location = self._location_input.text().strip()
        if name and location:
            safe_name = "".join(c for c in name if c.isalnum() or c in " _-")
            safe_name = safe_name.strip().replace(" ", "_")
            return str(Path(location) / f"{safe_name}.qda")
        return ""
