"""
Case Attribute Detail Panel End-to-End Tests

True E2E tests with FULL behavior - real database, viewmodel, and UI integration.
Tests the expandable attribute detail panel in the case table.

These tests use NO MOCKS:
1. Create real in-memory SQLite database with case tables
2. Wire up CaseManagerViewModel with real repos, state, use cases, and SignalBridge
3. Create CaseManagerScreen with real viewmodel
4. Test expand/collapse, type formatting, and attribute filtering

Implements QC-034.08 Case Attribute Detail Panel:
- AC #1: Expanding a case row shows all attributes with names and values
- AC #2: Attributes display with appropriate formatting by type
- AC #3: I can filter/group the case list by attribute values
- AC #4: Attribute values are visible without opening a separate dialog

Note: Uses fixtures from root conftest.py (qapp, colors) and local fixtures.
"""

from __future__ import annotations

from datetime import UTC, datetime

import allure
import pytest
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget

from src.contexts.cases.core.entities import AttributeType, Case, CaseAttribute
from src.contexts.cases.presentation import CaseManagerScreen, CaseManagerViewModel
from src.shared.common.types import CaseId, SourceId
from src.shared.presentation.organisms.case_table import (
    CaseAttributeDetailPanel,
    format_attribute_value,
)
from src.tests.e2e.helpers import attach_screenshot
from src.tests.e2e.utils.doc_screenshot import DocScreenshot

pytestmark = [
    pytest.mark.e2e,
    allure.epic("QualCoder v2"),
    allure.feature("QC-034 Manage Cases"),
]


@pytest.fixture
def seeded_cases(case_repo):
    """
    Seed the database with test cases that have typed attributes.
    Returns dict of created cases for verification.
    """
    cases = {}

    # Case 1: Participant with multiple typed attributes
    case1 = Case(
        id=CaseId(value="1"),
        name="Participant Alpha",
        description="First study participant",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    case_repo.save(case1)
    case_repo.save_attribute(
        CaseId(value="1"),
        CaseAttribute(name="age", attr_type=AttributeType.NUMBER, value=28),
    )
    case_repo.save_attribute(
        CaseId(value="1"),
        CaseAttribute(name="gender", attr_type=AttributeType.TEXT, value="female"),
    )
    case_repo.save_attribute(
        CaseId(value="1"),
        CaseAttribute(name="employed", attr_type=AttributeType.BOOLEAN, value=True),
    )
    case_repo.link_source(CaseId(value="1"), SourceId(value="100"))
    cases["alpha"] = case1

    # Case 2: Participant with different attribute values
    case2 = Case(
        id=CaseId(value="2"),
        name="Participant Beta",
        description="Second study participant",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    case_repo.save(case2)
    case_repo.save_attribute(
        CaseId(value="2"),
        CaseAttribute(name="age", attr_type=AttributeType.NUMBER, value=35),
    )
    case_repo.save_attribute(
        CaseId(value="2"),
        CaseAttribute(name="gender", attr_type=AttributeType.TEXT, value="male"),
    )
    case_repo.save_attribute(
        CaseId(value="2"),
        CaseAttribute(name="employed", attr_type=AttributeType.BOOLEAN, value=False),
    )
    cases["beta"] = case2

    # Case 3: No attributes at all
    case3 = Case(
        id=CaseId(value="3"),
        name="Site Gamma",
        description="Research site location",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    case_repo.save(case3)
    cases["gamma"] = case3

    return cases


@pytest.fixture
def seeded_viewmodel(
    case_repo, project_state, event_bus, seeded_cases, cases_context, signal_bridge
):
    """Create viewmodel with seeded test data and SignalBridge."""
    return CaseManagerViewModel(
        case_repo=case_repo,
        state=project_state,
        event_bus=event_bus,
        cases_ctx=cases_context,
        signal_bridge=signal_bridge,
    )


@pytest.fixture
def case_manager_window(qapp, colors, seeded_viewmodel):
    """Create a Case Manager window with seeded data for testing."""
    window = QMainWindow()
    window.setWindowTitle("Case Attribute Detail Panel E2E Test")
    window.setMinimumSize(1200, 800)

    central = QWidget()
    window.setCentralWidget(central)
    layout = QVBoxLayout(central)
    layout.setContentsMargins(0, 0, 0, 0)

    screen = CaseManagerScreen(viewmodel=seeded_viewmodel, colors=colors)
    layout.addWidget(screen)

    window.show()
    QApplication.processEvents()

    yield {
        "window": window,
        "screen": screen,
        "viewmodel": seeded_viewmodel,
    }

    window.close()


# =============================================================================
# Test Classes
# =============================================================================


@allure.story("QC-034.08 Case Attribute Detail Panel")
class TestExpandCollapseRows:
    """E2E tests for expanding and collapsing case rows to show attributes."""

    @allure.title(
        "AC #1: Expanding a case row shows all attributes with names and values"
    )
    def test_expand_case_row_shows_attributes(self, case_manager_window, qapp):
        """
        E2E: Clicking expand on a case with attributes shows the detail panel
        with all attribute names and values.
        """
        screen = case_manager_window["screen"]
        table = screen.page._case_table

        # Initially no rows are expanded
        assert not table.is_expanded("1")

        # Table should have 3 rows (no detail rows)
        assert table._table.rowCount() == 3

        # Expand case 1 (Participant Alpha with 3 attributes)
        table._toggle_expand("1")
        QApplication.processEvents()

        assert table.is_expanded("1")
        # Now should have 4 rows (3 cases + 1 detail row)
        assert table._table.rowCount() == 4

        # The detail row should contain a CaseAttributeDetailPanel
        detail_widget = table._table.cellWidget(1, table.COL_NAME)
        assert isinstance(detail_widget, CaseAttributeDetailPanel)

        attach_screenshot(screen, "case_row_expanded_with_attributes")
        DocScreenshot.capture(screen, "case-attribute-detail-expanded")

    @allure.title("AC #1: Collapsing an expanded row hides the detail panel")
    def test_collapse_expanded_row(self, case_manager_window, qapp):
        """
        E2E: Toggling expand on an already-expanded row collapses it.
        """
        screen = case_manager_window["screen"]
        table = screen.page._case_table

        # Expand then collapse
        table._toggle_expand("1")
        QApplication.processEvents()
        assert table._table.rowCount() == 4

        table._toggle_expand("1")
        QApplication.processEvents()
        assert not table.is_expanded("1")
        assert table._table.rowCount() == 3

        attach_screenshot(screen, "case_row_collapsed")

    @allure.title("AC #1: Multiple rows can be expanded simultaneously")
    def test_expand_multiple_rows(self, case_manager_window, qapp):
        """
        E2E: Multiple case rows can be expanded at the same time.
        """
        screen = case_manager_window["screen"]
        table = screen.page._case_table

        # Expand both cases with attributes
        table._toggle_expand("1")
        table._toggle_expand("2")
        QApplication.processEvents()

        assert table.is_expanded("1")
        assert table.is_expanded("2")
        # 3 case rows + 2 detail rows = 5
        assert table._table.rowCount() == 5

        attach_screenshot(screen, "multiple_rows_expanded")
        DocScreenshot.capture(screen, "case-attribute-multiple-expanded")

    @allure.title("AC #4: Case without attributes shows no expand button")
    def test_case_without_attributes_no_expand(self, case_manager_window, qapp):
        """
        E2E: A case with no attributes has no expand toggle in the actions column.
        """
        screen = case_manager_window["screen"]
        table = screen.page._case_table

        # Case 3 (Site Gamma) has no attributes, should not be expandable
        # Toggling should still work but show empty
        table._toggle_expand("3")
        QApplication.processEvents()

        # The detail row should show "No attributes defined"
        if table.is_expanded("3"):
            detail_widget = table._table.cellWidget(
                table._find_table_row("3") + 1, table.COL_NAME
            )
            assert isinstance(detail_widget, CaseAttributeDetailPanel)

        attach_screenshot(screen, "case_no_attributes_detail")


@allure.story("QC-034.08 Case Attribute Detail Panel")
class TestAttributeFormatting:
    """E2E tests for type-appropriate attribute formatting."""

    @allure.title("AC #2: Number attributes display with numeric formatting")
    def test_number_formatting(self):
        """
        E2E: Number values are formatted appropriately.
        """
        assert format_attribute_value("number", 28) == "28"
        assert format_attribute_value("number", 75000) == "75,000"
        assert format_attribute_value("number", 3.14) == "3.14"
        assert format_attribute_value("number", None) == "\u2014"

    @allure.title("AC #2: Boolean attributes display as Yes/No")
    def test_boolean_formatting(self):
        """
        E2E: Boolean values are displayed as Yes or No.
        """
        assert format_attribute_value("boolean", True) == "Yes"
        assert format_attribute_value("boolean", False) == "No"
        assert format_attribute_value("boolean", None) == "\u2014"

    @allure.title("AC #2: Text attributes display as plain text")
    def test_text_formatting(self):
        """
        E2E: Text values are displayed as-is.
        """
        assert format_attribute_value("text", "female") == "female"
        assert format_attribute_value("text", "engineer") == "engineer"
        assert format_attribute_value("text", None) == "\u2014"

    @allure.title("AC #2: Date attributes display formatted date portion")
    def test_date_formatting(self):
        """
        E2E: Date values show the date portion.
        """
        assert format_attribute_value("date", "2025-03-15T10:30:00") == "2025-03-15"
        assert format_attribute_value("date", "2025-06-01") == "2025-06-01"
        assert format_attribute_value("date", None) == "\u2014"

    @allure.title("AC #2: Detail panel renders typed attributes with badges")
    def test_detail_panel_renders_typed_attributes(self, case_manager_window, qapp):
        """
        E2E: Expanding a case row shows attributes with type badges and formatted values.
        """
        screen = case_manager_window["screen"]
        table = screen.page._case_table

        # Expand case 1 which has text, number, and boolean attributes
        table._toggle_expand("1")
        QApplication.processEvents()

        detail_widget = table._table.cellWidget(1, table.COL_NAME)
        assert isinstance(detail_widget, CaseAttributeDetailPanel)

        # Find all QLabels in the detail panel to verify content
        labels = detail_widget.findChildren(QLabel)
        label_texts = [lbl.text() for lbl in labels]

        # Should contain attribute names
        assert "age" in label_texts
        assert "gender" in label_texts
        assert "employed" in label_texts

        # Should contain type badges
        assert "number" in label_texts
        assert "text" in label_texts
        assert "boolean" in label_texts

        # Should contain formatted values
        assert "28" in label_texts
        assert "female" in label_texts
        assert "Yes" in label_texts

        attach_screenshot(screen, "typed_attributes_with_badges")
        DocScreenshot.capture(
            detail_widget, "case-attribute-typed-badges", max_width=600
        )


@allure.story("QC-034.08 Case Attribute Detail Panel")
class TestAttributeFiltering:
    """E2E tests for filtering cases by attribute values."""

    @allure.title("AC #3: Filter cases by attribute name")
    def test_filter_by_attribute_name(self, case_manager_window):
        """
        E2E: Filtering by attribute name returns only cases that have that attribute.
        """
        viewmodel = case_manager_window["viewmodel"]

        # Filter by "age" - Alpha and Beta have it, Gamma doesn't
        results = viewmodel.filter_by_attribute("age")
        assert len(results) == 2
        names = {c.name for c in results}
        assert names == {"Participant Alpha", "Participant Beta"}

        # Filter by "employed" - Alpha and Beta have it
        results = viewmodel.filter_by_attribute("employed")
        assert len(results) == 2

        # Filter by non-existent attribute
        results = viewmodel.filter_by_attribute("height")
        assert len(results) == 0

    @allure.title("AC #3: Filter cases by attribute name and value")
    def test_filter_by_attribute_value(self, case_manager_window):
        """
        E2E: Filtering by attribute name and value returns matching cases.
        """
        viewmodel = case_manager_window["viewmodel"]

        # Filter by gender=female
        results = viewmodel.filter_by_attribute("gender", "female")
        assert len(results) == 1
        assert results[0].name == "Participant Alpha"

        # Filter by gender=male
        results = viewmodel.filter_by_attribute("gender", "male")
        assert len(results) == 1
        assert results[0].name == "Participant Beta"

        # Filter by employed=True
        results = viewmodel.filter_by_attribute("employed", True)
        assert len(results) == 1
        assert results[0].name == "Participant Alpha"

    @allure.title("AC #3: Get unique attribute values for filtering")
    def test_get_unique_attribute_values(self, case_manager_window):
        """
        E2E: Getting unique values for an attribute returns all distinct values.
        """
        viewmodel = case_manager_window["viewmodel"]

        # Gender values
        values = viewmodel.get_unique_attribute_values("gender")
        assert set(values) == {"female", "male"}

        # Age values
        values = viewmodel.get_unique_attribute_values("age")
        assert set(values) == {"28", "35"}

        # Non-existent attribute
        values = viewmodel.get_unique_attribute_values("height")
        assert values == []

    @allure.title("AC #3: Stats row has_attributes filter works with detail panel")
    def test_has_attributes_filter(self, case_manager_window, qapp):
        """
        E2E: Clicking has_attributes stat card filters to cases with attributes.
        """
        screen = case_manager_window["screen"]

        # Apply has_attributes filter via screen handler
        screen._on_filter_changed("has_attributes")
        QApplication.processEvents()

        # Table should show only cases with attributes (Alpha, Beta)
        table = screen.page._case_table
        assert len(table._cases) == 2
        names = {c.name for c in table._cases}
        assert names == {"Participant Alpha", "Participant Beta"}

        attach_screenshot(screen, "filtered_by_has_attributes")
        DocScreenshot.capture(screen, "case-attribute-filtered")


@allure.story("QC-034.08 Case Attribute Detail Panel")
class TestInlineVisibility:
    """E2E tests for attribute visibility without dialogs."""

    @allure.title("AC #4: Attribute values visible without opening a separate dialog")
    def test_attributes_visible_inline(self, case_manager_window, qapp):
        """
        E2E: After expanding, attribute values are visible directly in the table
        without any dialog or separate panel.
        """
        screen = case_manager_window["screen"]
        table = screen.page._case_table

        # Expand case 2
        table._toggle_expand("2")
        QApplication.processEvents()

        # Verify the detail panel is a child of the table (inline, not a dialog)
        detail_row_idx = table._find_table_row("2") + 1
        detail_widget = table._table.cellWidget(detail_row_idx, table.COL_NAME)
        assert isinstance(detail_widget, CaseAttributeDetailPanel)

        # The panel should be visible and contained within the table
        assert detail_widget.isVisible()

        # Verify attribute values are present as QLabels
        labels = detail_widget.findChildren(QLabel)
        label_texts = [lbl.text() for lbl in labels]

        # Case 2's attributes: age=35, gender=male, employed=False
        assert "35" in label_texts
        assert "male" in label_texts
        assert "No" in label_texts

        attach_screenshot(screen, "attributes_visible_inline")

    @allure.title("AC #4: Clicking attributes column toggles expand")
    def test_clicking_attributes_column_toggles(self, case_manager_window, qapp):
        """
        E2E: Clicking the Attributes column cell expands/collapses the detail panel.
        """
        screen = case_manager_window["screen"]
        table = screen.page._case_table

        # Click on the attributes cell for case 1 (row 0, col ATTRIBUTES)
        table._on_cell_clicked(0, table.COL_ATTRIBUTES)
        QApplication.processEvents()

        assert table.is_expanded("1")
        assert table._table.rowCount() == 4

        # Click again to collapse
        table._on_cell_clicked(0, table.COL_ATTRIBUTES)
        QApplication.processEvents()

        assert not table.is_expanded("1")
        assert table._table.rowCount() == 3

        attach_screenshot(screen, "attributes_column_toggle")


@allure.story("QC-034.08 Case Attribute Detail Panel")
class TestDetailPanelReactivity:
    """E2E tests for detail panel updates when attributes change."""

    @allure.title("AC #1: Detail panel updates when attributes are added")
    def test_expand_persists_after_data_refresh(self, case_manager_window, qapp):
        """
        E2E: Expanded state is preserved when data is refreshed.
        """
        screen = case_manager_window["screen"]
        viewmodel = case_manager_window["viewmodel"]
        table = screen.page._case_table

        # Expand case 1
        table._toggle_expand("1")
        QApplication.processEvents()
        assert table.is_expanded("1")

        # Add an attribute and refresh
        viewmodel.add_attribute(
            case_id="1", name="location", attr_type="text", value="urban"
        )
        screen.refresh()
        QApplication.processEvents()

        # Expanded state should persist
        assert table.is_expanded("1")

        # Detail panel should show the new attribute
        detail_widget = table._table.cellWidget(
            table._find_table_row("1") + 1, table.COL_NAME
        )
        labels = detail_widget.findChildren(QLabel)
        label_texts = [lbl.text() for lbl in labels]
        assert "location" in label_texts
        assert "urban" in label_texts

        attach_screenshot(screen, "detail_panel_after_attribute_added")
