"""
Case Table Organism

Data table for displaying and managing cases in a project.
Supports selection, sorting, row actions, and expandable attribute detail panels.

Implements QC-034 presentation layer:
- AC #1-4: Researcher can manage cases through UI

Implements QC-034.08 Case Attribute Detail Panel:
- AC #1: Expanding a case row shows all attributes with names and values
- AC #2: Attributes display with appropriate formatting by type
- AC #4: Attribute values are visible without opening a separate dialog
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from design_system import ColorPalette, get_colors
from design_system.icons import Icon, get_qicon
from design_system.tokens import RADIUS, SPACING, TYPOGRAPHY, hex_to_rgba

from ..dto import CaseAttributeDTO, CaseDTO


def format_attribute_value(attr_type: str, value: object) -> str:
    """Format an attribute value based on its type for display."""
    if value is None:
        return "—"
    if attr_type == "boolean":
        return "Yes" if value else "No"
    if attr_type == "number":
        if isinstance(value, float) and not value.is_integer():
            return f"{value:,.2f}"
        return f"{int(value):,}" if isinstance(value, (int, float)) else str(value)
    if attr_type == "date":
        s = str(value)
        # Show date portion only if ISO format
        return s[:10] if len(s) >= 10 else s
    return str(value)


def _type_badge_color(attr_type: str, colors: ColorPalette) -> tuple[str, str]:
    """Return (background, text) color for an attribute type badge."""
    mapping = {
        "text": (colors.info_light, colors.info),
        "number": (colors.success_light, colors.success),
        "boolean": (colors.warning_light, colors.warning),
        "date": (colors.secondary_light, colors.secondary),
    }
    return mapping.get(attr_type, (colors.surface_light, colors.text_secondary))


class CaseAttributeDetailPanel(QFrame):
    """
    Inline panel showing all attributes for a case.

    Displays attributes in a grid: [Name] [Type Badge] [Value]
    Designed to be embedded as a detail row inside CaseTable.

    Implements QC-034.08:
    - AC #1: Shows all attributes with names and values
    - AC #2: Type-appropriate formatting (text, number, boolean, date)
    - AC #4: Visible without opening a separate dialog
    """

    def __init__(
        self,
        attributes: list[CaseAttributeDTO],
        colors: ColorPalette | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._colors = colors or get_colors()
        self._attributes = attributes
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(f"""
            CaseAttributeDetailPanel {{
                background-color: {hex_to_rgba(self._colors.primary, 0.03)};
                border: none;
                border-top: 1px solid {self._colors.border};
            }}
        """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(SPACING.xl + 40, SPACING.sm, SPACING.xl, SPACING.sm)
        outer.setSpacing(0)

        if not self._attributes:
            empty = QLabel("No attributes defined")
            empty.setStyleSheet(f"""
                color: {self._colors.text_hint};
                font-size: {TYPOGRAPHY.text_xs}px;
                font-style: italic;
            """)
            outer.addWidget(empty)
            return

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(SPACING.lg)
        grid.setVerticalSpacing(SPACING.xs)

        for row_idx, attr in enumerate(self._attributes):
            # Name
            name_label = QLabel(attr.name)
            name_label.setStyleSheet(f"""
                color: {self._colors.text_secondary};
                font-size: {TYPOGRAPHY.text_xs}px;
                font-weight: {TYPOGRAPHY.weight_medium};
            """)
            grid.addWidget(name_label, row_idx, 0)

            # Type badge
            bg, fg = _type_badge_color(attr.attr_type, self._colors)
            badge = QLabel(attr.attr_type)
            badge.setFixedWidth(60)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet(f"""
                background-color: {bg};
                color: {fg};
                font-size: {TYPOGRAPHY.text_xs - 1}px;
                font-weight: {TYPOGRAPHY.weight_medium};
                border-radius: {RADIUS.sm}px;
                padding: 1px {SPACING.xs}px;
            """)
            grid.addWidget(badge, row_idx, 1)

            # Value
            formatted = format_attribute_value(attr.attr_type, attr.value)
            value_label = QLabel(formatted)
            value_label.setStyleSheet(f"""
                color: {self._colors.text_primary};
                font-size: {TYPOGRAPHY.text_xs}px;
            """)
            grid.addWidget(value_label, row_idx, 2)

        grid.setColumnStretch(2, 1)
        outer.addLayout(grid)


class CaseTableRow(QWidget):
    """Custom widget for case name cell with icon."""

    def __init__(
        self,
        name: str,
        description: str | None,
        colors: ColorPalette = None,
        parent=None,
    ):
        super().__init__(parent)
        self._colors = colors or get_colors()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(SPACING.sm, SPACING.sm, SPACING.sm, SPACING.sm)
        layout.setSpacing(SPACING.md)

        # Case icon
        icon_frame = QFrame()
        icon_frame.setFixedSize(36, 36)
        icon_frame.setStyleSheet(f"""
            background-color: {hex_to_rgba(self._colors.primary, 0.15)};
            border-radius: {RADIUS.md}px;
        """)
        icon_layout = QVBoxLayout(icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_widget = Icon(
            "mdi6.account-outline",
            size=18,
            color=self._colors.primary,
            colors=self._colors,
        )
        icon_layout.addWidget(icon_widget)
        layout.addWidget(icon_frame)

        # Case info
        info_layout = QVBoxLayout()
        info_layout.setContentsMargins(0, 0, 0, 0)
        info_layout.setSpacing(2)

        name_label = QLabel(name)
        name_label.setStyleSheet(f"""
            color: {self._colors.text_primary};
            font-size: {TYPOGRAPHY.text_sm}px;
            font-weight: {TYPOGRAPHY.weight_medium};
        """)
        info_layout.addWidget(name_label)

        if description:
            desc_label = QLabel(
                description[:50] + "..." if len(description) > 50 else description
            )
            desc_label.setStyleSheet(f"""
                color: {self._colors.text_secondary};
                font-size: {TYPOGRAPHY.text_xs}px;
            """)
            info_layout.addWidget(desc_label)

        layout.addLayout(info_layout)
        layout.addStretch()


class CaseTable(QFrame):
    """
    Data table for displaying cases with expandable attribute detail panels.

    Signals:
        case_clicked: Emitted when a case row is clicked (case_id)
        case_double_clicked: Emitted when a case row is double-clicked (case_id)
        selection_changed: Emitted when selection changes (list of case_ids)
        delete_cases: Emitted for bulk delete action (list of case_ids)
        link_source: Emitted to link source to case (case_id)
        edit_case: Emitted to edit a case (case_id)
    """

    case_clicked = Signal(str)
    case_double_clicked = Signal(str)
    selection_changed = Signal(list)
    delete_cases = Signal(list)
    link_source = Signal(str)
    edit_case = Signal(str)

    # Column indices
    COL_CHECKBOX = 0
    COL_NAME = 1
    COL_SOURCES = 2
    COL_ATTRIBUTES = 3
    COL_ACTIONS = 4

    def __init__(self, colors: ColorPalette = None, parent=None):
        super().__init__(parent)
        self._colors = colors or get_colors()
        self._cases: list[CaseDTO] = []
        self._selected_ids: set[str] = set()
        # Track which case IDs are expanded (QC-034.08 AC #1)
        self._expanded_ids: set[str] = set()

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """Setup the table UI."""
        self.setStyleSheet(f"""
            CaseTable {{
                background-color: {self._colors.surface};
                border: 1px solid {self._colors.border};
                border-radius: {RADIUS.lg}px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Create table
        self._table = QTableWidget()
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels(
            ["", "Name", "Sources", "Attributes", "Actions"]
        )

        # Style header
        header = self._table.horizontalHeader()
        header.setStyleSheet(f"""
            QHeaderView::section {{
                background-color: {self._colors.surface_light};
                color: {self._colors.text_secondary};
                font-size: {TYPOGRAPHY.text_xs}px;
                font-weight: {TYPOGRAPHY.weight_medium};
                padding: {SPACING.sm}px {SPACING.md}px;
                border: none;
                border-bottom: 1px solid {self._colors.border};
            }}
        """)
        header.setSectionResizeMode(self.COL_CHECKBOX, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_NAME, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_SOURCES, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_ATTRIBUTES, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_ACTIONS, QHeaderView.ResizeMode.Fixed)

        self._table.setColumnWidth(self.COL_CHECKBOX, 40)
        self._table.setColumnWidth(self.COL_SOURCES, 80)
        self._table.setColumnWidth(self.COL_ATTRIBUTES, 100)
        self._table.setColumnWidth(self.COL_ACTIONS, 100)

        # Hide vertical header
        self._table.verticalHeader().setVisible(False)

        # Selection behavior
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        # Style table
        self._table.setStyleSheet(f"""
            QTableWidget {{
                background-color: transparent;
                border: none;
                gridline-color: {self._colors.border};
            }}
            QTableWidget::item {{
                padding: {SPACING.sm}px;
                border-bottom: 1px solid {self._colors.border};
            }}
            QTableWidget::item:selected {{
                background-color: {hex_to_rgba(self._colors.primary, 0.1)};
            }}
        """)

        layout.addWidget(self._table)

    def _connect_signals(self):
        """Connect internal signals."""
        self._table.cellClicked.connect(self._on_cell_clicked)
        self._table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)

    def set_cases(self, cases: list[CaseDTO]):
        """Set the cases to display."""
        self._cases = cases
        self._populate_table()

    def _populate_table(self):
        """Populate table with case data, inserting detail rows for expanded cases."""
        # Calculate total rows: each case = 1 row, expanded cases get +1 detail row
        total_rows = len(self._cases) + sum(
            1 for c in self._cases if c.id in self._expanded_ids
        )
        self._table.setRowCount(total_rows)

        table_row = 0
        for case in self._cases:
            self._table.setRowHeight(table_row, 60)
            self._populate_case_row(table_row, case)
            table_row += 1

            # Insert detail row if expanded (QC-034.08 AC #1)
            if case.id in self._expanded_ids:
                self._populate_detail_row(table_row, case)
                table_row += 1

    def _populate_case_row(self, row: int, case: CaseDTO):
        """Populate a single case data row."""
        # Checkbox
        checkbox = QCheckBox()
        checkbox.setStyleSheet(f"""
            QCheckBox {{
                margin-left: {SPACING.md}px;
            }}
        """)
        checkbox.stateChanged.connect(
            lambda state, cid=case.id: self._on_checkbox_changed(cid, state)
        )
        checkbox_widget = QWidget()
        checkbox_layout = QHBoxLayout(checkbox_widget)
        checkbox_layout.setContentsMargins(0, 0, 0, 0)
        checkbox_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        checkbox_layout.addWidget(checkbox)
        self._table.setCellWidget(row, self.COL_CHECKBOX, checkbox_widget)

        # Name with icon
        name_widget = CaseTableRow(
            name=case.name,
            description=case.description,
            colors=self._colors,
        )
        self._table.setCellWidget(row, self.COL_NAME, name_widget)

        # Also set text for sorting/searching
        name_item = QTableWidgetItem(case.name)
        name_item.setData(Qt.ItemDataRole.UserRole, case.id)
        self._table.setItem(row, self.COL_NAME, name_item)

        # Sources count
        sources_item = QTableWidgetItem(str(case.source_count))
        sources_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self._table.setItem(row, self.COL_SOURCES, sources_item)

        # Attributes count — clickable expand/collapse indicator
        attr_count = len(case.attributes)
        is_expanded = case.id in self._expanded_ids
        if attr_count > 0:
            chevron = "▾" if is_expanded else "▸"
            attrs_text = f"{chevron} {attr_count}"
        else:
            attrs_text = str(attr_count)
        attrs_item = QTableWidgetItem(attrs_text)
        attrs_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self._table.setItem(row, self.COL_ATTRIBUTES, attrs_item)

        # Actions (expand + link + edit)
        actions_widget = self._create_actions_widget(case.id, has_attributes=attr_count > 0)
        self._table.setCellWidget(row, self.COL_ACTIONS, actions_widget)

    def _populate_detail_row(self, row: int, case: CaseDTO):
        """Insert a detail row with the attribute panel spanning all columns."""
        # Calculate height based on attribute count
        attr_count = max(len(case.attributes), 1)
        detail_height = SPACING.sm * 2 + attr_count * 22
        self._table.setRowHeight(row, detail_height)

        # Create the detail panel
        panel = CaseAttributeDetailPanel(
            attributes=case.attributes,
            colors=self._colors,
        )
        # Span across all columns by placing in the Name column (stretches)
        self._table.setCellWidget(row, self.COL_NAME, panel)
        self._table.setSpan(row, self.COL_NAME, 1, 4)

        # Make the checkbox cell empty for detail rows
        empty_item = QTableWidgetItem("")
        empty_item.setFlags(Qt.ItemFlag.NoItemFlags)
        self._table.setItem(row, self.COL_CHECKBOX, empty_item)

    def _create_actions_widget(self, case_id: str, has_attributes: bool = False) -> QWidget:
        """Create action buttons for a row."""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(SPACING.xs, 0, SPACING.xs, 0)
        layout.setSpacing(SPACING.xs)

        btn_style = f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: {RADIUS.sm}px;
            }}
            QPushButton:hover {{
                background-color: {self._colors.surface_light};
            }}
        """

        # Expand/collapse button (QC-034.08 AC #1)
        if has_attributes:
            is_expanded = case_id in self._expanded_ids
            expand_icon = "mdi6.chevron-up" if is_expanded else "mdi6.chevron-down"
            expand_btn = QPushButton()
            expand_btn.setIcon(
                get_qicon(expand_icon, color=self._colors.text_secondary)
            )
            expand_btn.setToolTip("Collapse attributes" if is_expanded else "Expand attributes")
            expand_btn.setFixedSize(28, 28)
            expand_btn.setStyleSheet(btn_style)
            expand_btn.clicked.connect(lambda _, cid=case_id: self._toggle_expand(cid))
            layout.addWidget(expand_btn)

        # Link source button
        link_btn = QPushButton()
        link_btn.setIcon(
            get_qicon("mdi6.link-variant", color=self._colors.text_secondary)
        )
        link_btn.setToolTip("Link Source")
        link_btn.setFixedSize(28, 28)
        link_btn.setStyleSheet(btn_style)
        link_btn.clicked.connect(lambda: self.link_source.emit(case_id))
        layout.addWidget(link_btn)

        # Edit button
        edit_btn = QPushButton()
        edit_btn.setIcon(
            get_qicon("mdi6.pencil-outline", color=self._colors.text_secondary)
        )
        edit_btn.setToolTip("Edit Case")
        edit_btn.setFixedSize(28, 28)
        edit_btn.setStyleSheet(btn_style)
        edit_btn.clicked.connect(lambda: self.edit_case.emit(case_id))
        layout.addWidget(edit_btn)

        layout.addStretch()
        return widget

    def _toggle_expand(self, case_id: str):
        """Toggle the expanded state for a case row (QC-034.08 AC #1).

        Surgically inserts or removes the detail row instead of rebuilding
        the entire table, for better performance with large case lists.
        """
        # Find the case and its current table row
        case_row = self._find_table_row(case_id)
        if case_row is None:
            return

        case_idx = self._case_index_from_row(case_row)
        if case_idx is None:
            return
        case = self._cases[case_idx]

        if case_id in self._expanded_ids:
            # Collapse: remove the detail row below
            self._expanded_ids.discard(case_id)
            detail_row = case_row + 1
            if detail_row < self._table.rowCount():
                self._table.removeRow(detail_row)
            # Update the case row (chevron + actions)
            self._populate_case_row(case_row, case)
        else:
            # Expand: insert a detail row below
            self._expanded_ids.add(case_id)
            detail_row = case_row + 1
            self._table.insertRow(detail_row)
            self._populate_detail_row(detail_row, case)
            # Update the case row (chevron + actions)
            self._populate_case_row(case_row, case)

    def _find_table_row(self, case_id: str) -> int | None:
        """Find the table row index for a case ID."""
        table_row = 0
        for case in self._cases:
            if case.id == case_id:
                return table_row
            table_row += 1
            if case.id in self._expanded_ids:
                table_row += 1
        return None

    def is_expanded(self, case_id: str) -> bool:
        """Check if a case row is expanded."""
        return case_id in self._expanded_ids

    def _case_index_from_row(self, row: int) -> int | None:
        """Map a table row back to the index in self._cases, skipping detail rows."""
        table_row = 0
        for idx, case in enumerate(self._cases):
            if table_row == row:
                return idx
            table_row += 1
            if case.id in self._expanded_ids:
                if table_row == row:
                    return None  # This is a detail row
                table_row += 1
        return None

    def _on_cell_clicked(self, row: int, col: int):
        """Handle cell click."""
        idx = self._case_index_from_row(row)
        if idx is None:
            return
        case = self._cases[idx]

        # Clicking the Attributes column toggles expand if case has attributes
        if col == self.COL_ATTRIBUTES and case.attributes:
            self._toggle_expand(case.id)
            return

        self.case_clicked.emit(case.id)

    def _on_cell_double_clicked(self, row: int, _col: int):
        """Handle cell double-click."""
        idx = self._case_index_from_row(row)
        if idx is not None:
            self.case_double_clicked.emit(self._cases[idx].id)

    def _on_selection_changed(self):
        """Handle selection change."""
        selected_ids = list(self._selected_ids)
        self.selection_changed.emit(selected_ids)

    def _on_checkbox_changed(self, case_id: str, state: int):
        """Handle checkbox state change."""
        if state == Qt.CheckState.Checked.value:
            self._selected_ids.add(case_id)
        else:
            self._selected_ids.discard(case_id)
        self.selection_changed.emit(list(self._selected_ids))

    def get_selected_ids(self) -> list[str]:
        """Get list of selected case IDs."""
        return list(self._selected_ids)

    def clear_selection(self):
        """Clear all selections."""
        self._selected_ids.clear()
        # Uncheck all checkboxes
        for row in range(self._table.rowCount()):
            widget = self._table.cellWidget(row, self.COL_CHECKBOX)
            if widget:
                checkbox = widget.findChild(QCheckBox)
                if checkbox:
                    checkbox.setChecked(False)
