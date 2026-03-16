"""
E2E Test Fixtures

Shared fixtures for end-to-end tests.

IMPORTANT: E2E tests NEVER use mocks. All dependencies are real:
- Real in-memory SQLite database
- Real repositories
- Real ViewModels calling use cases directly

For unit tests with mocks, see src/presentation/viewmodels/tests/mocks.py
"""

from __future__ import annotations

import allure
import pytest
from PySide6.QtWidgets import QApplication
from sqlalchemy import create_engine

from src.contexts.projects.infra.schema import create_all_contexts, drop_all_contexts
from src.shared.infra.event_bus import EventBus


def pytest_configure(config):
    """Disable allure plugin when not generating a report (avoids memory overhead)."""
    if not getattr(config.option, "allure_report_dir", None):
        plugin = config.pluginmanager.get_plugin("allure_pytest")
        if plugin:
            config.pluginmanager.unregister(plugin)


# =============================================================================
# Pytest Hooks for Allure Screenshots
# =============================================================================


def _capture_all_visible_widgets() -> list[bytes]:
    """Capture screenshots of all visible top-level widgets."""
    screenshots = []
    try:
        app = QApplication.instance()
        if app:
            for widget in app.topLevelWidgets():
                if widget.isVisible() and widget.width() > 0 and widget.height() > 0:
                    pixmap = widget.grab()
                    from io import BytesIO

                    buffer = BytesIO()
                    pixmap.save(buffer, "PNG")
                    screenshots.append(
                        (
                            widget.objectName() or widget.__class__.__name__,
                            buffer.getvalue(),
                        )
                    )
    except Exception:
        pass
    return screenshots


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Capture screenshot after every E2E test call for Allure reports."""
    outcome = yield
    report = outcome.get_result()

    if report.when == "call":
        screenshots = _capture_all_visible_widgets()
        for name, data in screenshots:
            suffix = "_failure" if report.failed else ""
            attachment_name = (
                f"screenshot_{name}{suffix}"
                if len(screenshots) > 1
                else f"screenshot{suffix}"
            )
            allure.attach(
                data,
                name=attachment_name,
                attachment_type=allure.attachment_type.PNG,
            )


# =============================================================================
# Database Fixtures
# =============================================================================


@pytest.fixture
def db_engine():
    """Create in-memory SQLite engine for E2E testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    create_all_contexts(engine)
    yield engine
    drop_all_contexts(engine)
    engine.dispose()


@pytest.fixture
def db_connection(db_engine):
    """Create a database connection."""
    conn = db_engine.connect()
    yield conn
    conn.close()


# =============================================================================
# AppContext Fixture (shared by MCP tool E2E tests)
# =============================================================================


@pytest.fixture
def app_context():
    """Create a real AppContext for E2E testing of MCP tools."""
    from src.shared.infra.app_context import create_app_context

    ctx = create_app_context()
    ctx.start()
    yield ctx
    ctx.stop()


# =============================================================================
# Event Bus Fixture
# =============================================================================


@pytest.fixture
def event_bus():
    """Create event bus for reactive updates."""
    return EventBus(history_size=100)


# =============================================================================
# MCP Tool Fixtures
# =============================================================================


@pytest.fixture
def coding_tools(app_context):
    """Create CodingTools instance bound to the test AppContext."""
    from src.contexts.coding.interface.mcp_tools import CodingTools

    return CodingTools(ctx=app_context)


class MCPClient:
    """Test client that makes real HTTP calls to an embedded MCP server.

    Starts a real ``MCPServerManager`` on a background thread with its own
    asyncio event loop, then sends actual ``POST /tools/{name}`` HTTP
    requests via ``httpx.Client`` — the exact same transport an AI agent uses.

    Provides the same ``execute()`` API as ``CodingTools`` for drop-in use.
    """

    def __init__(self, base_url: str):
        import httpx

        self._http = httpx.Client(base_url=base_url, timeout=30.0)

    def execute(self, tool_name: str, arguments: dict) -> dict:
        """Execute a tool via HTTP POST to the MCP server."""
        response = self._http.post(
            f"/tools/{tool_name}",
            json={"arguments": arguments},
        )
        assert response.status_code == 200, (
            f"MCP HTTP {response.status_code}: {response.text}"
        )
        return response.json()

    def list_tools(self) -> list[str]:
        """List all registered tool names via HTTP GET."""
        response = self._http.get("/tools")
        assert response.status_code == 200
        return [t["name"] for t in response.json()["tools"]]

    def close(self):
        self._http.close()


def _get_free_port() -> int:
    """Bind to port 0 to get an OS-assigned free port, then release it."""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


def _start_mcp_server_in_thread(mcp_server, port: int):
    """Start the MCP aiohttp server in a background thread with its own event loop."""
    import asyncio
    import socket
    import threading

    loop = asyncio.new_event_loop()
    ready = threading.Event()
    startup_error: list[Exception] = []

    def _run():
        asyncio.set_event_loop(loop)

        async def _serve_and_signal():
            # Start the server's internal serve coroutine
            loop.create_task(mcp_server.serve_async())
            # Wait until the port is accepting connections
            for _ in range(100):
                try:
                    with socket.create_connection(("localhost", port), timeout=0.05):
                        ready.set()
                        return
                except (ConnectionRefusedError, OSError):
                    await asyncio.sleep(0.05)
            # Port never opened — record the failure (Copilot review #2)
            startup_error.append(
                RuntimeError(f"MCP server failed to start on port {port} after 5s")
            )
            ready.set()

        loop.run_until_complete(_serve_and_signal())
        # Keep the loop running so the server stays alive
        loop.run_forever()

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    ready.wait(timeout=10)
    if startup_error:
        raise startup_error[0]
    return thread, loop


@pytest.fixture
def mcp_server(app_context):
    """Start a real MCP HTTP server and return an MCPClient for tool execution.

    Launches ``MCPServerManager`` on a background thread with its own asyncio
    event loop, waits for the HTTP port to accept connections, then yields an
    ``MCPClient`` that makes real HTTP ``POST /tools/{name}`` requests.

    Usage in tests is identical to ``coding_tools``::

        def test_something(mcp_server):
            result = mcp_server.execute("create_code", {"name": "X", "color": "#FF0000"})
            assert result["success"]
    """
    from src.shared.infra.mcp_server import MCPServerManager

    port = _get_free_port()
    server = MCPServerManager(ctx=app_context, port=port, debug=True)
    thread, loop = _start_mcp_server_in_thread(server, port)

    client = MCPClient(f"http://localhost:{port}")

    # Verify the MCP server is accepting HTTP requests
    tools = client.list_tools()
    assert len(tools) > 0, "MCP server has no tools registered"
    assert "create_code" in tools, "MCP server missing coding tools"
    assert "list_codes" in tools, "MCP server missing coding tools"

    yield client

    # Cleanup — schedule stop on the server's own event loop to avoid
    # cross-thread asyncio.Event access (Copilot review #1)
    client.close()
    loop.call_soon_threadsafe(server.stop)
    loop.call_soon_threadsafe(loop.stop)
    thread.join(timeout=5)
    loop.close()


# =============================================================================
# Repository Fixtures
# =============================================================================


@pytest.fixture
def case_repo(db_connection):
    """Create a real case repository."""
    from src.contexts.cases.infra.case_repository import SQLiteCaseRepository

    return SQLiteCaseRepository(db_connection)


@pytest.fixture
def code_repo(db_connection):
    """Create a real code repository."""
    from src.contexts.coding.infra.repositories import SQLiteCodeRepository

    return SQLiteCodeRepository(db_connection)


@pytest.fixture
def segment_repo(db_connection):
    """Create a real segment repository."""
    from src.contexts.coding.infra.repositories import SQLiteSegmentRepository

    return SQLiteSegmentRepository(db_connection)


@pytest.fixture
def category_repo(db_connection):
    """Create a real category repository."""
    from src.contexts.coding.infra.repositories import SQLiteCategoryRepository

    return SQLiteCategoryRepository(db_connection)


@pytest.fixture
def source_repo(db_connection):
    """Create a real source repository."""
    from src.contexts.sources.infra.source_repository import SQLiteSourceRepository

    return SQLiteSourceRepository(db_connection)


@pytest.fixture
def folder_repo(db_connection):
    """Create a real folder repository."""
    from src.contexts.folders.infra.folder_repository import SQLiteFolderRepository

    return SQLiteFolderRepository(db_connection)


# =============================================================================
# Context Fixtures (bundles of repositories)
# =============================================================================


@pytest.fixture
def cases_context(case_repo):
    """Create a real cases context."""
    from src.shared.infra.app_context import CasesContext

    return CasesContext(case_repo=case_repo)


@pytest.fixture
def signal_bridge(event_bus):
    """Create and start CasesSignalBridge for reactive UI updates."""
    from src.contexts.cases.interface.signal_bridge import CasesSignalBridge

    CasesSignalBridge.clear_instance()
    bridge = CasesSignalBridge.instance(event_bus)
    bridge.start()
    yield bridge
    bridge.stop()
    CasesSignalBridge.clear_instance()


@pytest.fixture
def coding_context_bundle(code_repo, segment_repo):
    """Create a real coding context bundle."""
    from src.shared.infra.app_context import CodingContext

    return CodingContext(
        code_repo=code_repo,
        category_repo=None,  # Not needed for most tests
        segment_repo=segment_repo,
        av_segment_repo=None,  # Created by individual tests if needed
    )


# =============================================================================
# Project State Fixture (with test project for E2E)
# =============================================================================


@pytest.fixture
def project_state():
    """
    Create a real project state with a test project.

    For E2E tests, we need state.project to be set (not None)
    because use cases check for an open project.
    """
    from datetime import UTC, datetime
    from pathlib import Path

    from src.contexts.projects.core.entities import Project, ProjectId
    from src.shared.infra.state import ProjectState

    state = ProjectState()

    # Create a minimal project for testing
    project = Project(
        id=ProjectId(value="test-project"),
        name="Test Project",
        path=Path("/tmp/test_project.qda"),
        created_at=datetime.now(UTC),
    )

    # Set the project on state
    state.project = project

    return state


# =============================================================================
# ViewModel Fixtures (connected to REAL repositories)
# =============================================================================


@pytest.fixture
def case_viewmodel(case_repo, project_state, event_bus, cases_context):
    """
    Create a CaseManagerViewModel with real dependencies.

    This is the actual production setup, not a mock.
    """
    from src.contexts.cases.presentation import CaseManagerViewModel

    return CaseManagerViewModel(
        case_repo=case_repo,
        state=project_state,
        event_bus=event_bus,
        cases_ctx=cases_context,
    )


# =============================================================================
# Full Application Fixtures (tests real wiring from main.py)
# =============================================================================


@pytest.fixture
def wired_app(qapp, colors, tmp_path):
    """
    Create a fully-wired QualCoderApp with an open test project.

    This fixture tests the REAL wiring logic from main.py:
    - Calls actual _setup_shell() method
    - Calls actual _wire_viewmodels() method
    - Uses real signal bridges, repositories, and viewmodels

    Provides:
    - Real in-memory database with schema
    - All signal bridges started
    - ViewModels wired to screens (via main.py's _wire_viewmodels)
    - Asyncio event loop (mirrors production qasync loop)
    - Ready for user interaction simulation

    Flow tested:
    Screen → ViewModel → Coordinator → Handler → Repository
    → EventBus → SignalBridge → ViewModel → Screen
    """
    from PySide6.QtWidgets import QApplication

    from src.contexts.cases.interface.signal_bridge import CasesSignalBridge
    from src.contexts.coding.interface.signal_bridge import CodingSignalBridge
    from src.main import QualCoderApp
    from src.shared.infra.app_context import create_app_context
    from src.shared.infra.signal_bridge.projects import ProjectSignalBridge
    from src.shared.presentation.services import DialogService

    # Clear singletons for test isolation
    CodingSignalBridge.clear_instance()
    CasesSignalBridge.clear_instance()
    ProjectSignalBridge.clear_instance()

    # Create app instance without calling __init__ (to avoid QApplication conflict)
    # Then set up attributes the same way __init__ does
    app = QualCoderApp.__new__(QualCoderApp)
    app._app = qapp
    app._colors = colors
    app._ctx = create_app_context()
    app._dialog_service = DialogService(app._ctx)

    # Create and start signal bridges (same as main.py __init__)
    from src.contexts.cases.interface.signal_bridge import CasesSignalBridge
    from src.contexts.storage.interface.signal_bridge import StorageSignalBridge

    app._project_signal_bridge = ProjectSignalBridge.instance(app._ctx.event_bus)
    app._project_signal_bridge.start()
    app._coding_signal_bridge = CodingSignalBridge.instance(app._ctx.event_bus)
    app._coding_signal_bridge.start()
    app._storage_signal_bridge = StorageSignalBridge.instance(app._ctx.event_bus)
    app._storage_signal_bridge.start()
    app._cases_signal_bridge = CasesSignalBridge.instance(app._ctx.event_bus)
    app._cases_signal_bridge.start()
    app._shell = None
    app._screens = {}
    app._current_project_path = None
    app._code_created_connection = None

    # Create and open test project (this initializes bounded contexts)
    project_path = tmp_path / "test_project.qda"
    create_result = app._ctx.create_project("Test Project", str(project_path))
    assert create_result.is_success, f"Failed to create project: {create_result.error}"

    open_result = app._ctx.open_project(str(project_path))
    assert open_result.is_success, f"Failed to open project: {open_result.error}"

    # Call the REAL wiring methods from main.py
    # This is what we're testing - the actual wiring logic
    app._setup_shell()
    app._wire_viewmodels()

    # Set proper size for headless screenshots
    app._shell.resize(1280, 800)
    app._shell.show()
    QApplication.processEvents()

    yield {
        "app": app,
        "shell": app._shell,
        "screens": app._screens,
        "ctx": app._ctx,
        "event_bus": app._ctx.event_bus,
        "coding_signal_bridge": app._coding_signal_bridge,
        "project_signal_bridge": app._project_signal_bridge,
        "project_path": project_path,
    }

    # Cleanup
    if app._shell:
        app._shell.close()
    app._ctx.stop()
    CodingSignalBridge.clear_instance()
    CasesSignalBridge.clear_instance()
    ProjectSignalBridge.clear_instance()


@pytest.fixture
def seeded_app(wired_app):
    """
    Wired app with pre-seeded test data.

    Extends wired_app with:
    - 2 text sources with content
    - 3 codes (ready for coding operations)

    Use this fixture when tests need data to work with.
    """
    from PySide6.QtWidgets import QApplication

    from src.contexts.coding.core.entities import Code, CodeId, Color
    from src.contexts.sources.core.entities import Source, SourceType
    from src.shared.common.types import SourceId

    ctx = wired_app["ctx"]

    # Seed sources
    source1 = Source(
        id=SourceId.new(),
        name="interview_01.txt",
        fulltext="This is a positive experience. The learning was great. I enjoyed the process.",
        source_type=SourceType.TEXT,
    )
    source2 = Source(
        id=SourceId.new(),
        name="interview_02.txt",
        fulltext="This was challenging. I struggled with some topics. But I persevered.",
        source_type=SourceType.TEXT,
    )
    ctx.sources_context.source_repo.save(source1)
    ctx.sources_context.source_repo.save(source2)

    # Seed codes
    code1 = Code(id=CodeId.new(), name="Positive", color=Color.from_hex("#00FF00"))
    code2 = Code(id=CodeId.new(), name="Challenge", color=Color.from_hex("#FF0000"))
    code3 = Code(id=CodeId.new(), name="Learning", color=Color.from_hex("#0000FF"))
    ctx.coding_context.code_repo.save(code1)
    ctx.coding_context.code_repo.save(code2)
    ctx.coding_context.code_repo.save(code3)

    # Repos no longer auto-commit; commit seeded data
    if ctx.session:
        ctx.session.commit()

    # Process events to ensure UI is updated
    QApplication.processEvents()

    wired_app["seeded"] = {
        "sources": [source1, source2],
        "codes": [code1, code2, code3],
    }

    return wired_app


@pytest.fixture
def coding_screen_ready(seeded_app):
    """
    Navigate to coding screen with first source loaded.

    Use this fixture for tests that need:
    - A fully wired app
    - Seeded data (sources and codes)
    - Coding screen visible with a document loaded
    """
    from PySide6.QtWidgets import QApplication

    app = seeded_app["app"]
    source = seeded_app["seeded"]["sources"][0]

    # Navigate to coding screen (uses main.py's _on_menu_click)
    app._on_menu_click("coding")
    QApplication.processEvents()

    # Load source into coding screen (uses main.py's _on_navigate_to_coding)
    app._on_navigate_to_coding(str(source.id.value))
    QApplication.processEvents()

    return seeded_app


# =============================================================================
# Exchange Test Helpers (shared across import/export E2E tests)
# =============================================================================


@pytest.fixture
def exchange_tools(
    code_repo, category_repo, segment_repo, source_repo, case_repo, event_bus
):
    """Create ExchangeTools wired through ExchangeCoordinator."""
    from src.contexts.exchange.interface.mcp_tools import ExchangeTools
    from src.contexts.exchange.presentation.coordinator import ExchangeCoordinator

    coordinator = ExchangeCoordinator(
        code_repo=code_repo,
        category_repo=category_repo,
        segment_repo=segment_repo,
        source_repo=source_repo,
        case_repo=case_repo,
        event_bus=event_bus,
    )
    return ExchangeTools(coordinator=coordinator)


@pytest.fixture
def make_qdpx():
    """Factory fixture for creating QDPX test archives."""
    import zipfile

    def _make(tmp_path, xml_content, source_files=None, filename="test.qdpx"):
        qdpx_path = tmp_path / filename
        with zipfile.ZipFile(qdpx_path, "w") as zf:
            zf.writestr("project.qde", xml_content)
            if source_files:
                for name, content in source_files.items():
                    zf.writestr(name, content)
        return qdpx_path

    return _make


@pytest.fixture
def create_rqda_db():
    """Factory fixture for creating RQDA test databases with standard schema."""
    import sqlite3

    def _create(path):
        conn = sqlite3.connect(str(path))
        c = conn.cursor()
        c.execute("""CREATE TABLE source (
            name TEXT, id INTEGER PRIMARY KEY, file TEXT,
            memo TEXT, owner TEXT, date TEXT, status INTEGER DEFAULT 1
        )""")
        c.execute("""CREATE TABLE freecode (
            name TEXT, memo TEXT, owner TEXT, date TEXT,
            id INTEGER PRIMARY KEY, status INTEGER DEFAULT 1, color TEXT
        )""")
        c.execute("""CREATE TABLE coding (
            cid INTEGER, fid INTEGER, seltext TEXT,
            selfirst INTEGER, selend INTEGER,
            status INTEGER DEFAULT 1, owner TEXT, date TEXT, memo TEXT
        )""")
        c.execute("""CREATE TABLE codecat (
            name TEXT, cid INTEGER, catid INTEGER,
            owner TEXT, date TEXT, memo TEXT, status INTEGER DEFAULT 1
        )""")
        c.execute("""CREATE TABLE cases (
            name TEXT, memo TEXT, owner TEXT, date TEXT,
            id INTEGER PRIMARY KEY, status INTEGER DEFAULT 1
        )""")
        conn.commit()
        return conn, path

    return _create
