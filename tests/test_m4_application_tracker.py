from datetime import date, timedelta
from pathlib import Path
import sys
from fastapi.testclient import TestClient
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.main import app  # noqa: E402
from app.models.m4_schemas import (  # noqa: E402
    ApplicationStage,
    InterviewOutcome,
    InterviewStatus,
    ReminderUrgency,
)
from app.services.application_tracker_service import ApplicationTrackerService  # noqa: E402


@pytest.fixture
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_tracker.db"
    monkeypatch.setenv("APPLICATION_TRACKER_DB_PATH", str(db_file))
    ApplicationTrackerService._instances.clear()
    with TestClient(app) as client:
        yield client, db_file
    ApplicationTrackerService._instances.clear()


def test_crud_and_sqlite_persistence_across_restarts(isolated_client):
    client, db_file = isolated_client

    # Verify M1-M3 + M4 routes are mounted cleanly in OpenAPI schema
    openapi_paths = set(client.get("/openapi.json").json()["paths"].keys())
    assert "/api/v1/tracker/applications" in openapi_paths
    assert "/api/v1/tracker/dashboard" in openapi_paths
    assert "/api/v1/tracker/reminders" in openapi_paths
    assert "/api/v1/agents/skill-gap" in openapi_paths
    assert "/api/v1/jobs/semantic-search" in openapi_paths
    assert "/api/v1/applications/kanban" in openapi_paths

    # Create Saved application
    create_payload = {
        "job_id": "job_025",
        "company_name": "Cohere",
        "role_title": "Enterprise Web Platform Intern",
        "job_description": "Build full-stack AI enterprise tools.",
        "location": "Toronto / Remote",
        "application_url": "https://cohere.com/careers/intern",
        "deadline_date": (date.today() + timedelta(days=5)).isoformat(),
        "notes": "Focus on Docker and React projects.",
        "match_score": 88.5,
    }
    res_create = client.post("/api/v1/tracker/applications", json=create_payload)
    assert res_create.status_code == 201
    created = res_create.json()
    app_id = created["id"]
    assert created["status"] == ApplicationStage.SAVED.value
    assert created["applied_date"] is None
    assert len(created["stage_history"]) == 1
    assert created["stage_history"][0]["new_stage"] == ApplicationStage.SAVED.value
    assert db_file.exists()

    # Fetch single application
    res_get = client.get(f"/api/v1/tracker/applications/{app_id}")
    assert res_get.status_code == 200
    assert res_get.json()["company_name"] == "Cohere"

    # Update fields via PATCH
    patch_payload = {
        "location": "San Francisco, CA",
        "interview_round": "Technical Screen",
        "interview_status": InterviewStatus.SCHEDULED.value,
        "interview_date": (date.today() + timedelta(days=3)).isoformat(),
        "follow_up_date": (date.today() + timedelta(days=1)).isoformat(),
        "follow_up_action": "Send thank-you note after screening",
        "notes": "Updated interview notes and schedule.",
    }
    res_patch = client.patch(
        f"/api/v1/tracker/applications/{app_id}", json=patch_payload
    )
    assert res_patch.status_code == 200
    patched = res_patch.json()
    assert patched["location"] == "San Francisco, CA"
    assert patched["interview_status"] == InterviewStatus.SCHEDULED.value
    assert patched["interview_round"] == "Technical Screen"

    # Simulate backend restart by clearing singleton cache and re-instantiating service
    ApplicationTrackerService._instances.clear()
    restarted_service = ApplicationTrackerService.get_instance()
    persisted = restarted_service.get_application(app_id)
    assert persisted is not None
    assert persisted.company_name == "Cohere"
    assert persisted.notes == "Updated interview notes and schedule."
    assert persisted.match_score == 88.5

    # Delete application & confirm 404 thereafter
    res_del = client.delete(f"/api/v1/tracker/applications/{app_id}")
    assert res_del.status_code == 200
    assert res_del.json()["status"] == "deleted"

    res_missing = client.get(f"/api/v1/tracker/applications/{app_id}")
    assert res_missing.status_code == 404
    assert client.delete(f"/api/v1/tracker/applications/{app_id}").status_code == 404


def test_all_10_stage_transitions_history_and_auto_applied_date(isolated_client):
    client, _ = isolated_client

    # App created directly with Applied should auto-populate applied_date
    res_direct_applied = client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Stripe",
            "role_title": "Backend Infrastructure Intern",
            "status": ApplicationStage.APPLIED.value,
        },
    )
    assert res_direct_applied.status_code == 201
    assert res_direct_applied.json()["applied_date"] == date.today().isoformat()

    # App traversing full lifecycle through all stages
    res_base = client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Google",
            "role_title": "Generative AI Intern",
            "status": ApplicationStage.SAVED.value,
        },
    )
    app_id = res_base.json()["id"]
    assert res_base.json()["applied_date"] is None

    transitions = [
        (ApplicationStage.PLANNING_TO_APPLY, "Prepared resume checklist"),
        (ApplicationStage.APPLIED, "Submitted online portal application"),
        (ApplicationStage.APPLICATION_UNDER_REVIEW, "Recruiter confirmed review"),
        (ApplicationStage.SHORTLISTED, "Passed initial resume screening"),
        (ApplicationStage.INTERVIEW_SCHEDULED, "Booked 60-min technical panel"),
        (ApplicationStage.INTERVIEW_COMPLETED, "Completed architecture + coding round"),
        (ApplicationStage.OFFER_RECEIVED, "Received verbal + written offer"),
    ]

    prev = ApplicationStage.SAVED.value
    for idx, (stage, note) in enumerate(transitions, start=2):
        res_tr = client.patch(
            f"/api/v1/tracker/applications/{app_id}/status",
            json={"new_stage": stage.value, "note": note},
        )
        assert res_tr.status_code == 200
        body = res_tr.json()
        assert body["status"] == stage.value
        assert len(body["stage_history"]) == idx
        latest = body["stage_history"][-1]
        assert latest["previous_stage"] == prev
        assert latest["new_stage"] == stage.value
        assert latest["note"] == note
        assert latest["changed_at"]
        if stage == ApplicationStage.APPLIED:
            assert body["applied_date"] == date.today().isoformat()
        prev = stage.value

    # Also test Rejected & Withdrawn stages
    res_rej = client.post(
        "/api/v1/tracker/applications",
        json={"company_name": "Meta", "role_title": "Production Engineering Intern"},
    )
    rej_id = res_rej.json()["id"]
    res_rej_patch = client.patch(
        f"/api/v1/tracker/applications/{rej_id}",
        json={"status": ApplicationStage.REJECTED.value, "status_note": "Position filled"},
    )
    assert res_rej_patch.status_code == 200
    assert res_rej_patch.json()["status"] == ApplicationStage.REJECTED.value
    assert res_rej_patch.json()["stage_history"][-1]["note"] == "Position filled"

    res_wd = client.post(
        "/api/v1/tracker/applications",
        json={"company_name": "Netflix", "role_title": "Data Platform Intern"},
    )
    wd_id = res_wd.json()["id"]
    res_wd_tr = client.patch(
        f"/api/v1/tracker/applications/{wd_id}/status",
        json={"new_stage": ApplicationStage.WITHDRAWN.value, "note": "Accepted Google offer"},
    )
    assert res_wd_tr.status_code == 200
    assert res_wd_tr.json()["status"] == ApplicationStage.WITHDRAWN.value


def test_attach_m3_materials(isolated_client):
    client, _ = isolated_client

    res = client.post(
        "/api/v1/tracker/applications",
        json={
            "job_id": "job_001",
            "company_name": "Anthropic",
            "role_title": "AI Safety Systems Intern",
        },
    )
    app_id = res.json()["id"]

    # Attach resume only first
    res_mat1 = client.post(
        f"/api/v1/tracker/applications/{app_id}/materials",
        json={"tailored_resume_markdown": "# Daksh Singh\n## Skills\nPython, PyTorch"},
    )
    assert res_mat1.status_code == 200
    assert "PyTorch" in res_mat1.json()["tailored_resume_markdown"]
    assert res_mat1.json()["cover_letter_markdown"] is None

    # Attach cover letter without overwriting existing resume
    res_mat2 = client.post(
        f"/api/v1/tracker/applications/{app_id}/materials",
        json={"cover_letter_markdown": "Dear Hiring Team at Anthropic,\n\nSincerely,\nDaksh Singh"},
    )
    assert res_mat2.status_code == 200
    assert "PyTorch" in res_mat2.json()["tailored_resume_markdown"]
    assert "Anthropic" in res_mat2.json()["cover_letter_markdown"]

    assert (
        client.post(
            "/api/v1/tracker/applications/nonexistent-id/materials",
            json={"tailored_resume_markdown": "Test"},
        ).status_code
        == 404
    )


def test_search_filtering_and_sorting(isolated_client):
    client, _ = isolated_client

    samples = [
        {
            "company_name": "Cloudflare",
            "role_title": "Distributed Systems Intern",
            "status": ApplicationStage.APPLIED.value,
            "applied_date": "2026-12-01",
            "deadline_date": "2026-12-20",
            "notes": "Rust and Go microservices",
        },
        {
            "company_name": "Databricks",
            "role_title": "Spark Query Engine Intern",
            "status": ApplicationStage.INTERVIEW_SCHEDULED.value,
            "applied_date": "2026-12-05",
            "deadline_date": "2026-12-12",
            "notes": "Focus on query optimization",
        },
        {
            "company_name": "Figma",
            "role_title": "WebGL Rendering Intern",
            "status": ApplicationStage.REJECTED.value,
            "applied_date": "2026-11-20",
            "deadline_date": "2026-11-30",
            "notes": "C++ graphics role",
        },
        {
            "company_name": "OpenAI",
            "role_title": "Inference Engineering Intern",
            "status": ApplicationStage.OFFER_RECEIVED.value,
            "applied_date": "2026-11-25",
            "deadline_date": "2026-12-08",
            "notes": "GPU optimization notes",
        },
    ]
    for s in samples:
        assert client.post("/api/v1/tracker/applications", json=s).status_code == 201

    # Search by company, role, and notes
    assert client.get("/api/v1/tracker/applications?search=cloudflare").json()["total"] == 1
    assert client.get("/api/v1/tracker/applications?search=Spark Query").json()["total"] == 1
    assert client.get("/api/v1/tracker/applications?search=GPU optimization").json()["total"] == 1

    # Filter by exact status
    by_status = client.get(
        f"/api/v1/tracker/applications?status={ApplicationStage.INTERVIEW_SCHEDULED.value}"
    ).json()
    assert by_status["total"] == 1
    assert by_status["items"][0]["company_name"] == "Databricks"

    # Lifecycle active vs completed
    active = client.get("/api/v1/tracker/applications?lifecycle=active").json()
    assert active["total"] == 2
    assert {i["company_name"] for i in active["items"]} == {"Cloudflare", "Databricks"}

    completed = client.get("/api/v1/tracker/applications?lifecycle=completed").json()
    assert completed["total"] == 2
    assert {i["company_name"] for i in completed["items"]} == {"Figma", "OpenAI"}

    # Date range filters
    dl_range = client.get(
        "/api/v1/tracker/applications?deadline_after=2026-12-01&deadline_before=2026-12-15"
    ).json()
    assert {i["company_name"] for i in dl_range["items"]} == {"Databricks", "OpenAI"}

    ap_range = client.get(
        "/api/v1/tracker/applications?applied_after=2026-12-01&applied_before=2026-12-06"
    ).json()
    assert {i["company_name"] for i in ap_range["items"]} == {"Cloudflare", "Databricks"}

    # Sort by company_name asc and deadline_date asc
    sorted_comp = client.get(
        "/api/v1/tracker/applications?sort_by=company_name&sort_order=asc"
    ).json()
    assert [i["company_name"] for i in sorted_comp["items"]] == [
        "Cloudflare",
        "Databricks",
        "Figma",
        "OpenAI",
    ]

    sorted_dl = client.get(
        "/api/v1/tracker/applications?sort_by=deadline_date&sort_order=asc"
    ).json()
    assert [i["company_name"] for i in sorted_dl["items"]] == [
        "Figma",
        "OpenAI",
        "Databricks",
        "Cloudflare",
    ]


def test_dashboard_analytics_and_reminders_urgency(isolated_client):
    client, _ = isolated_client
    today = date.today()

    # 1. Overdue Saved role with overdue follow-up
    client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Vercel",
            "role_title": "Next.js Platform Intern",
            "status": ApplicationStage.SAVED.value,
            "deadline_date": (today - timedelta(days=2)).isoformat(),
            "follow_up_date": (today - timedelta(days=1)).isoformat(),
            "follow_up_action": "Submit referral form",
        },
    )

    # 2. Urgent Planning to apply role (deadline in 1 day)
    client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Linear",
            "role_title": "Product Engineering Intern",
            "status": ApplicationStage.PLANNING_TO_APPLY.value,
            "deadline_date": (today + timedelta(days=1)).isoformat(),
        },
    )

    # 3. Upcoming deadline within 7 days (5 days) + scheduled interview in 2 days (urgent)
    client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Supabase",
            "role_title": "Database Systems Intern",
            "status": ApplicationStage.INTERVIEW_SCHEDULED.value,
            "applied_date": today.isoformat(),
            "deadline_date": (today + timedelta(days=5)).isoformat(),
            "interview_date": (today + timedelta(days=2)).isoformat(),
            "interview_round": "Technical",
            "interview_status": InterviewStatus.SCHEDULED.value,
            "follow_up_date": (today + timedelta(days=4)).isoformat(),
            "follow_up_action": "Confirm panelist link",
        },
    )

    # 4. Interview completed
    client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Scale AI",
            "role_title": "ML Evaluation Intern",
            "status": ApplicationStage.INTERVIEW_COMPLETED.value,
            "interview_status": InterviewStatus.COMPLETED.value,
            "interview_outcome": InterviewOutcome.PENDING.value,
        },
    )

    # 5. Completed applications (Offer, Rejected, Withdrawn) — must NOT emit reminders
    client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "NVIDIA",
            "role_title": "CUDA Systems Intern",
            "status": ApplicationStage.OFFER_RECEIVED.value,
            "deadline_date": today.isoformat(),
            "interview_status": InterviewStatus.COMPLETED.value,
            "interview_outcome": InterviewOutcome.PASSED.value,
        },
    )
    client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Adobe",
            "role_title": "ML Research Intern",
            "status": ApplicationStage.REJECTED.value,
        },
    )
    client.post(
        "/api/v1/tracker/applications",
        json={
            "company_name": "Atlassian",
            "role_title": "Cloud Platform Intern",
            "status": ApplicationStage.WITHDRAWN.value,
        },
    )

    # Verify Dashboard
    dash = client.get("/api/v1/tracker/dashboard").json()
    assert dash["total_applications"] == 7
    assert dash["active_applications"] == 4
    assert dash["completed_applications"] == 3
    assert dash["overdue_deadlines_count"] == 1
    assert dash["upcoming_deadlines_count"] == 2  # Linear (+1d) & Supabase (+5d)
    assert dash["interviews_scheduled_count"] == 1
    assert dash["interviews_completed_count"] == 2  # Scale AI + NVIDIA
    assert dash["offers_received_count"] == 1
    assert dash["rejected_count"] == 1
    assert dash["withdrawn_count"] == 1
    assert len(dash["stage_breakdown"]) == 10
    assert dash["stage_breakdown"][ApplicationStage.SAVED.value] == 1
    assert dash["stage_breakdown"][ApplicationStage.OFFER_RECEIVED.value] == 1
    assert len(dash["recent_activity"]) == 5

    # Verify Reminders
    rem = client.get("/api/v1/tracker/reminders?window_days=7").json()
    assert rem["window_days"] == 7

    # Deadlines only for non-submitted (Saved/Planning to apply): Vercel (overdue), Linear (urgent)
    dl_items = rem["upcoming_deadlines"]
    assert [i["company_name"] for i in dl_items] == ["Vercel", "Linear"]
    assert dl_items[0]["urgency"] == ReminderUrgency.OVERDUE.value
    assert dl_items[0]["days_remaining"] == -2
    assert dl_items[1]["urgency"] == ReminderUrgency.URGENT.value
    assert dl_items[1]["days_remaining"] == 1

    # Scheduled interviews: Supabase (+2d -> urgent)
    iv_items = rem["scheduled_interviews"]
    assert len(iv_items) == 1
    assert iv_items[0]["company_name"] == "Supabase"
    assert iv_items[0]["urgency"] == ReminderUrgency.URGENT.value

    # Follow-up actions: Vercel (overdue), Supabase (upcoming)
    fu_items = rem["follow_up_actions"]
    assert [i["company_name"] for i in fu_items] == ["Vercel", "Supabase"]
    assert fu_items[0]["urgency"] == ReminderUrgency.OVERDUE.value
    assert fu_items[1]["urgency"] == ReminderUrgency.UPCOMING.value

    # Pending applications: Vercel (overdue) and Linear (urgent)
    pending_items = rem["pending_applications"]
    assert {i["company_name"] for i in pending_items} == {"Vercel", "Linear"}
    assert rem["total_reminders"] == (
        len(dl_items) + len(iv_items) + len(fu_items) + len(pending_items)
    )
