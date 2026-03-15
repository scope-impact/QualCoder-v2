"""
Case MCP Tools - E2E Tests

Tests for AI agent-facing case tools: list_cases, get_case,
suggest_case_groupings, compare_cases.

Verifies tools are registered in the MCP server and work end-to-end
with real database fixtures.

Implements QC-034.05 List All Cases:
- AC #1: Agent can get list of all cases
- AC #2: Agent can see case attributes
- AC #3: Agent can see linked sources per case
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import allure
import pytest

from src.contexts.cases.core.entities import AttributeType, Case, CaseAttribute
from src.contexts.cases.interface.mcp_tools import ALL_CASE_TOOLS, CaseTools
from src.shared.common.types import CaseId, SourceId

pytestmark = [
    pytest.mark.e2e,
    allure.epic("QualCoder v2"),
    allure.feature("QC-034 Manage Cases"),
]


@dataclass
class _FakeCaseToolsContext:
    """Minimal context satisfying CaseToolsContext protocol."""

    state: Any
    cases_context: Any


def _make_tools(case_repo, project_state, cases_context):
    """Create CaseTools with real repos via a fake context."""
    ctx = _FakeCaseToolsContext(state=project_state, cases_context=cases_context)
    return CaseTools(ctx=ctx)


@pytest.fixture()
def seeded_cases(case_repo):
    """Seed three cases with attributes and source links."""
    now = datetime.now(tz=UTC)

    case_a = Case(
        id=CaseId.new(),
        name="Participant Alpha",
        description="First study participant",
        created_at=now,
        updated_at=now,
        attributes=[
            CaseAttribute(name="age", value="28", attr_type=AttributeType.NUMBER),
            CaseAttribute(name="gender", value="female", attr_type=AttributeType.TEXT),
        ],
        source_ids=(str(SourceId.new()),),
    )
    case_b = Case(
        id=CaseId.new(),
        name="Participant Beta",
        description="Second study participant",
        created_at=now,
        updated_at=now,
        attributes=[
            CaseAttribute(name="age", value="35", attr_type=AttributeType.NUMBER),
            CaseAttribute(name="gender", value="male", attr_type=AttributeType.TEXT),
        ],
        source_ids=(),
    )
    case_c = Case(
        id=CaseId.new(),
        name="Site Gamma",
        description="Research site",
        created_at=now,
        updated_at=now,
        attributes=[
            CaseAttribute(name="gender", value="female", attr_type=AttributeType.TEXT),
        ],
        source_ids=(),
    )
    case_repo.save(case_a)
    case_repo.save(case_b)
    case_repo.save(case_c)
    return case_a, case_b, case_c


@allure.story("QC-034.05 List All Cases")
class TestCaseMCPToolsRegistration:
    """Verify case tools are registered and discoverable."""

    @allure.title("AC #1: Case tool schemas are registered in ALL_CASE_TOOLS")
    def test_all_case_tools_registered(self):
        expected = {"list_cases", "get_case", "suggest_case_groupings", "compare_cases"}
        assert set(ALL_CASE_TOOLS.keys()) == expected

    @allure.title("AC #1: Tool schemas have valid MCP structure")
    def test_tool_schemas_structure(self):
        for name, tool_def in ALL_CASE_TOOLS.items():
            schema = tool_def.to_schema()
            assert schema["name"] == name
            assert "description" in schema
            assert "inputSchema" in schema


@allure.story("QC-034.05 List All Cases")
class TestListCasesMCP:
    """Test list_cases MCP tool end-to-end."""

    @allure.title("AC #1: Agent can get list of all cases")
    def test_list_cases_returns_all(
        self, case_repo, project_state, cases_context, seeded_cases
    ):
        tools = _make_tools(case_repo, project_state, cases_context)
        result = tools.execute("list_cases", {})

        assert result["success"] is True
        assert result["data"]["total_count"] == 3
        names = {c["name"] for c in result["data"]["cases"]}
        assert names == {"Participant Alpha", "Participant Beta", "Site Gamma"}

    @allure.title("AC #2: Agent can see case attributes")
    def test_list_cases_includes_attributes(
        self, case_repo, project_state, cases_context, seeded_cases
    ):
        tools = _make_tools(case_repo, project_state, cases_context)
        result = tools.execute("list_cases", {})

        alpha = next(
            c for c in result["data"]["cases"] if c["name"] == "Participant Alpha"
        )
        assert alpha["attribute_count"] == 2

    @allure.title("AC #3: Agent can see linked sources per case")
    def test_list_cases_includes_source_count(
        self, case_repo, project_state, cases_context, seeded_cases
    ):
        tools = _make_tools(case_repo, project_state, cases_context)
        result = tools.execute("list_cases", {})

        alpha = next(
            c for c in result["data"]["cases"] if c["name"] == "Participant Alpha"
        )
        assert alpha["source_count"] == 1

        beta = next(
            c for c in result["data"]["cases"] if c["name"] == "Participant Beta"
        )
        assert beta["source_count"] == 0

    @allure.title("AC #1: Empty project returns empty list")
    def test_list_cases_empty(self, case_repo, project_state, cases_context):
        tools = _make_tools(case_repo, project_state, cases_context)
        result = tools.execute("list_cases", {})

        assert result["success"] is True
        assert result["data"]["total_count"] == 0
        assert result["data"]["cases"] == []

    @allure.title("No project returns error")
    def test_list_cases_no_project(self, case_repo, project_state, cases_context):
        ctx = _FakeCaseToolsContext(state=None, cases_context=cases_context)
        tools = CaseTools(ctx=ctx)
        result = tools.execute("list_cases", {})

        assert result["success"] is False


@allure.story("QC-034.05 List All Cases")
class TestGetCaseMCP:
    """Test get_case MCP tool end-to-end."""

    @allure.title("AC #2: Agent can see full case details with attributes")
    def test_get_case_details(
        self, case_repo, project_state, cases_context, seeded_cases
    ):
        case_a, _, _ = seeded_cases
        tools = _make_tools(case_repo, project_state, cases_context)
        result = tools.execute("get_case", {"case_id": case_a.id.value})

        assert result["success"] is True
        data = result["data"]
        assert data["name"] == "Participant Alpha"
        assert len(data["attributes"]) == 2
        attr_names = {a["name"] for a in data["attributes"]}
        assert attr_names == {"age", "gender"}

    @allure.title("get_case with missing ID returns error")
    def test_get_case_missing_id(self, case_repo, project_state, cases_context):
        tools = _make_tools(case_repo, project_state, cases_context)
        result = tools.execute("get_case", {})

        assert result["success"] is False


@allure.story("QC-034.05 List All Cases")
class TestSuggestGroupingsMCP:
    """Test suggest_case_groupings MCP tool end-to-end."""

    @allure.title("Agent can see suggested groupings by attribute")
    def test_suggest_groupings(
        self, case_repo, project_state, cases_context, seeded_cases
    ):
        tools = _make_tools(case_repo, project_state, cases_context)
        result = tools.execute(
            "suggest_case_groupings",
            {"attribute_names": ["gender"], "min_group_size": 2},
        )

        assert result["success"] is True
        groupings = result["data"]["groupings"]
        # "female" group should have Alpha + Gamma
        female_group = next(
            (g for g in groupings if "female" in g.get("group_name", "")), None
        )
        assert female_group is not None
        assert len(female_group["cases"]) == 2
