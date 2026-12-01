from copy import copy as shallow_copy
from pathlib import Path
import openpyxl
import xlrd
from xlutils.copy import copy as xl_copy


def copy_row_style(ws, src_row: int, dst_row: int, max_col: int) -> None:
    if src_row in ws.row_dimensions and ws.row_dimensions[src_row].height:
        ws.row_dimensions[dst_row].height = ws.row_dimensions[src_row].height
    for col in range(1, max_col + 1):
        src_cell = ws.cell(src_row, col)
        dst_cell = ws.cell(dst_row, col)
        if src_cell.has_style:
            dst_cell.font = shallow_copy(src_cell.font)
            dst_cell.border = shallow_copy(src_cell.border)
            dst_cell.fill = shallow_copy(src_cell.fill)
            dst_cell.number_format = src_cell.number_format
            dst_cell.protection = shallow_copy(src_cell.protection)
            dst_cell.alignment = shallow_copy(src_cell.alignment)


def update_defect_tracker() -> None:
    path = Path("Internship_artifacts/Defect_Tracker_v0.1_M2_Logged.xlsx")
    wb = openpyxl.load_workbook(path)
    ws = wb["Defects"]

    new_defects = [
        (
            "DEF-M3-06",
            "Daksh Singh",
            "2026-11-29",
            "Uploaded PDF resume profile desync between Skill Gap Analysis and Career Assistant in /career-agents because PDF upload did not populate active CandidateProfile state.",
            "Sprint 3",
            "Daksh Singh",
            "User Interface",
            "Added POST /api/v1/agents/parse-resume endpoint and m3ApiClient.parseResume(file) so SharedContextBar.tsx parses uploaded PDFs immediately into active CandidateProfile state across all 4 agents.",
            "2026-11-29",
            "Closed",
            "Severity: High | Category: UI/Backend State Sync | Resolved",
        ),
        (
            "DEF-M3-07",
            "Daksh Singh",
            "2026-11-29",
            "Switching between the 4 Career Agents tabs in /career-agents unmounted inactive agent views and reset analysis reports, customized drafts, mock interview progress, and chat history.",
            "Sprint 3",
            "Daksh Singh",
            "User Interface",
            "Replaced conditional rendering with always-mounted visibility-toggled divs (block/hidden) keyed by candidateKey and jobKey in frontend/app/career-agents/page.tsx so tab state persists until candidate or job changes.",
            "2026-11-29",
            "Closed",
            "Severity: Medium | Category: UI State Persistence | Resolved",
        ),
        (
            "DEF-M3-08",
            "Daksh Singh",
            "2026-11-30",
            "M3.2 cover letter refinement returned 'Reviewed and validated current content...' or logged 'Applied Grounded Changes' for Docker without mutating the rendered cover letter due to template substring collision and narrow candidate.skills lookup.",
            "Sprint 3",
            "Daksh Singh",
            "Logical",
            "Updated customization_agent.py to extract verified skills from projects (tech_stack, technologies, description), work_experiences, certifications, and current_content; added singular/plural matching, distinct emphasis marker, and guaranteed body-paragraph insertion fallback; synced CustomizerView.tsx tab/payload handling.",
            "2026-11-30",
            "Closed",
            "Severity: High | Category: M3.2 Customizer & Wire Contract | Resolved",
        ),
        (
            "DEF-M3-09",
            "Daksh Singh",
            "2026-11-30",
            "M3.2 refinement guardrail rejected structural closing-line edits (e.g., 'Add one more line before Sincerely, Daksh Singh') as unowned skills, and Cover Letter preview rendered duplicate 'Daksh Singh' sign-off lines.",
            "Sprint 3",
            "Daksh Singh",
            "Logical",
            "Added structural keyword filtering and closing-line insertion support in customization_agent.py, and isolated sign-off parsing/filtering in CustomizerView.tsx so 'Sincerely,' and candidate name render strictly once.",
            "2026-11-30",
            "Closed",
            "Severity: Medium | Category: Guardrail & Sign-Off Rendering | Resolved",
        ),
    ]

    start_row = 13
    for offset, row_data in enumerate(new_defects):
        r = start_row + offset
        copy_row_style(ws, 12, r, 11)
        for col_idx, val in enumerate(row_data, start=1):
            ws.cell(r, col_idx).value = val

    wb.save(path)
    print(f"Updated {path} with DEF-M3-06..DEF-M3-09")


def update_unit_test_plan() -> None:
    path = Path("Internship_artifacts/Unit_Test_Plan_v0.1.xlsx")
    wb = openpyxl.load_workbook(path)
    ws = wb["UT"]

    new_cases = [
        (
            32,
            "TC-M3-06: M3.5 — Unified Next.js 15.5.29 Career Agents Workspace, PDF Sync & State Persistence",
            "Upload PDF resume in SharedContextBar (/career-agents), switch across all 4 agent tabs (Skill Gap, Customizer, Interview Prep, Career Assistant), and verify dynamic prerequisite banner and registered-user-only dropdown.",
            "Uploaded PDF parsed immediately via POST /api/v1/agents/parse-resume; preset sample profiles removed; all 4 agent views stay mounted across tab switches and reset only on candidateKey/jobKey change.",
            "Active CandidateProfile syncs across all 4 agents immediately on upload; tab results and chat history remain preserved across tab transitions; header cards render cleanly without M3 labels.",
            "Passed (PDF parse sync, tab state preservation, clean UI cards, and TypeScript tsc --noEmit verified with 0 errors, Date: 2026-11-30)",
        ),
        (
            33,
            "TC-M3-07: M3 Closure — End-to-End Refinement Guardrails, Regression Suite (16/16) & Frontend Build",
            "Execute pytest across tests/test_m3_*.py, test M3.2 cover letter Docker/distributed-system & closing-line refinement with single sign-off, and validate Next.js production build.",
            "All 13 /api/v1/agents/* endpoints, M3.2 refinement against Cohere cover letter (skills in projects only & structural edits), 16 M3 unit/endpoint tests, and frontend/ Next.js 15.5.29 build.",
            "16/16 pytest cases pass cleanly; M3.2 mutates cover letter and preserves single 'Sincerely,' sign-off without guardrail false positives; frontend TypeScript & npm run build pass.",
            "Passed (16/16 M3 pytest tests passed; M3.2 Cohere refinement & closing-line assertions passed; Next.js 15.5.29 TypeScript & build passed, Date: 2026-11-30)",
        ),
    ]

    for idx, row_data in enumerate(new_cases):
        r = 33 + idx
        copy_row_style(ws, 32, r, 6)
        for col_idx, val in enumerate(row_data, start=1):
            ws.cell(r, col_idx).value = val

    wb.save(path)
    print(f"Updated {path} with TC-M3-06..TC-M3-07")


def update_agile_template() -> None:
    path = Path("Internship_artifacts/Agile_Template_v0.1.xls")
    rb = xlrd.open_workbook(str(path), formatting_info=True)
    wb = xl_copy(rb)

    # 1. Product Backlog (Sheet 0): Add US-M3.5 at row 12
    sheet_pb = wb.get_sheet(0)
    us_m3_5 = (
        "Sprint 3",
        "Sprint 3",
        "US-M3.5",
        "Unified Next.js 15.5.29 Career Agents Workspace, PDF Sync & E2E Closure",
        "Must Have",
        "US-M3.4",
        "Daksh Singh",
        "Completed",
    )
    for col_idx, val in enumerate(us_m3_5):
        sheet_pb.write(12, col_idx, val)

    # 2. Sprint Backlog (Sheet 1): Add US-M3.5 tasks at rows 56..60
    sheet_sb = wb.get_sheet(1)
    m3_5_tasks = [
        (
            "US-M3.5",
            "TSK-M3.5-01",
            "Integrate unified /career-agents Next.js 15.5.29 workspace (SharedContextBar & 4 Agent Views)",
            "2026-11-29",
            "2026-11-29",
            "Daksh Singh",
            "UI Dev",
            "Completed",
        ),
        (
            "US-M3.5",
            "TSK-M3.5-02",
            "Expose POST /api/v1/agents/parse-resume & immediate PDF-to-CandidateProfile sync across agents",
            "2026-11-29",
            "2026-11-29",
            "Daksh Singh",
            "Development",
            "Completed",
        ),
        (
            "US-M3.5",
            "TSK-M3.5-03",
            "Preserve tab state via always-mounted views, clean cards, centralized banner & real-users-only selector",
            "2026-11-29",
            "2026-11-29",
            "Daksh Singh",
            "UI Dev",
            "Completed",
        ),
        (
            "US-M3.5",
            "TSK-M3.5-04",
            "Fix M3.2 cover letter skill extraction, guardrail structural-edit filter & single sign-off rendering",
            "2026-11-30",
            "2026-11-30",
            "Daksh Singh",
            "AI Engineering",
            "Completed",
        ),
        (
            "US-M3.5",
            "TSK-M3.5-05",
            "Verify 16/16 M3 pytest regression, Next.js build, README.md & Sprint 3 closure trackers",
            "2026-11-30",
            "2026-11-30",
            "Daksh Singh",
            "Testing",
            "Completed",
        ),
    ]
    for offset, t in enumerate(m3_5_tasks):
        r = 56 + offset
        for col_idx, val in enumerate(t):
            sheet_sb.write(r, col_idx, val)

    # 3. Stand up Meeting (Sheet 2): Add Day 5 & Day 6 at rows 11..12
    sheet_standup = wb.get_sheet(2)
    extra_standups = [
        (
            "Sprint 3",
            "Day 5",
            "Uploaded PDF resume profile desync between Skill Gap & Career Assistant, and tab switch state reset",
            "Added POST /api/v1/agents/parse-resume for immediate CandidateProfile sync, kept all 4 agent tabs mounted via CSS, removed sample presets, and centralized prerequisite alert",
        ),
        (
            "Sprint 3",
            "Day 6",
            "M3.2 cover letter refinement no-op on project-only skills, guardrail false positive on structural closing-line edits, and duplicate sign-off",
            "Enhanced customization_agent.py skill lookup & structural filtering, fixed CustomizerView.tsx sign-off rendering, verified 16/16 pytest & clean frontend build, and closed Milestone 3 trackers (2026-11-30)",
        ),
    ]
    for offset, s in enumerate(extra_standups):
        r = 11 + offset
        for col_idx, val in enumerate(s):
            sheet_standup.write(r, col_idx, val)

    # 4. Retrospection (Sheet 3): Update Sprint 3 row (index 3) end date & Action taken
    sheet_retro = wb.get_sheet(3)
    sheet_retro.write(3, 3, "2026-11-30")
    sheet_retro.write(
        3,
        8,
        "Milestone 3 completed and signed off (2026-11-30): 4 Career AI Agents, 13 FastAPI endpoints (/api/v1/agents/*), unified Next.js 15.5.29 UI, 16/16 pytest passing, 99.5% assistant eval, and all Sprint 3 defects (DEF-M3-01..09) closed.",
    )

    wb.save(str(path))
    print(f"Updated {path} with US-M3.5, Sprint 3 closure standups, and retrospection")


if __name__ == "__main__":
    update_defect_tracker()
    update_unit_test_plan()
    update_agile_template()
