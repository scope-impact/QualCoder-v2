# Plan: Identify & Execute Actual Next Task

## Discovery: Massive Status Drift

Cross-referencing backlog task statuses against `@allure.story` E2E test coverage reveals that **28+ tasks** are marked "To Do" but already have passing E2E tests and full implementations. The backlog is stale.

### Tasks marked "To Do" that are actually DONE:

| Task | Title | Evidence |
|------|-------|----------|
| QC-026.01 | Open Existing Project | `test_open_navigate_project_e2e.py` |
| QC-026.02 | Create New Project | `test_main_e2e.py`, `test_open_navigate_project_e2e.py` |
| QC-026.03 | View Source List | `test_open_navigate_project_e2e.py` |
| QC-026.04 | Switch Between Screens | `test_main_e2e.py`, `test_open_navigate_project_e2e.py` |
| QC-026.05 | Get Project Context | `test_open_navigate_project_e2e.py` |
| QC-026.06 | Navigate to Source | `test_open_navigate_project_e2e.py` |
| QC-027.01 | Import Text Document | `test_manage_sources_e2e.py` |
| QC-027.02 | Import PDF Document | `test_manage_sources_e2e.py` |
| QC-027.03 | Import Image Files | `test_manage_sources_e2e.py` |
| QC-027.04 | Import Audio/Video Files | `test_manage_sources_e2e.py` |
| QC-027.05 | Organize Sources | `test_folder_management_e2e.py`, `test_manage_sources_e2e.py` |
| QC-027.06 | View Source Metadata | `test_manage_sources_e2e.py` |
| QC-027.07 | Delete Source | `test_manage_sources_e2e.py` |
| QC-027.08 | List Sources | `test_manage_sources_e2e.py` |
| QC-027.09 | Read Source Content | `test_manage_sources_e2e.py` |
| QC-027.10 | Extract Source Metadata | `test_manage_sources_e2e.py` |
| QC-027.11 | Import Folder (Bulk) | `test_async_batch_import_e2e.py` |
| QC-028.07 | Suggest New Code | `test_ai_code_suggestions_e2e.py`, `test_code_management_e2e.py` |
| QC-028.08 | Detect Duplicate Codes | `test_ai_code_suggestions_e2e.py`, `test_code_management_e2e.py` |
| QC-029.07 | Apply Code to Text Range | `test_ai_text_coding_e2e.py` |
| QC-029.08 | Suggest Codes for Text | `test_ai_text_coding_e2e.py` |
| QC-032.06 | Find Similar Passages | `test_auto_code_e2e.py` |
| QC-038.01 | Configure Backups | `test_settings_e2e.py` |
| QC-038.02 | Change UI Theme | `test_settings_e2e.py` |
| QC-038.03 | Configure Fonts | `test_settings_e2e.py` |
| QC-038.04 | Select Language | `test_settings_e2e.py` |
| QC-038.05 | Configure Timestamp Format | `test_settings_e2e.py` |
| QC-047.* | S3/Storage subtasks | `test_storage_e2e.py` |
| QC-051.* | Firebase Analytics subtasks | `test_firebase_import_e2e.py` |

### Tasks marked "In Progress" (QC-034.01-.07) — need verification

QC-034.01-.04 have specific `@allure.story` tests. QC-034.05-.07 are covered under generic `QC-034 Manage Cases` stories. Need to verify all pass.

## Step 1: Batch-update stale task statuses

Update all 28+ tasks from "To Do" → "Done" (or verify In Progress → Done for QC-034).
This is necessary before identifying the true "next in line."

## Step 2: Verify tests pass for stale tasks

Run the full test suite to confirm nothing is broken:
```bash
QT_QPA_PLATFORM=offscreen make test-all
```

## Step 3: Identify the ACTUAL next task

After cleanup, the truly unimplemented tasks (no E2E tests, no implementation) are:

**Critical Path (blocks everything downstream):**
- **QC-045** — Complete Coding Context (Image + AV controllers & screens)

**Standalone / Lower Priority:**
- QC-034.08 — Case Attribute Detail Panel
- QC-032.07 — Batch Apply to Similar
- QC-030-031 — Image/AV coding (blocked by QC-045)
- QC-033 — Search & Find (blocked by QC-029, 030, 031)
- QC-035-037, QC-040-044 — all blocked or standalone future work

**Recommended next:** QC-034.08 (Case Attribute Detail Panel) — small, unblocked, closes out the cases epic. Then QC-045 for critical path.
