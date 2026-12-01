from sqlalchemy import select

from app.db.models import ProjectMember, User


def register(client, email):
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": email.split("@")[0],
            "password": "correct-horse-42",
        },
    )
    assert response.status_code == 201


def login(client, email):
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "correct-horse-42"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_dashboard_uses_only_authorized_persisted_records(client, db_session):
    register(client, "dashboard-owner@example.com")
    owner_headers = login(client, "dashboard-owner@example.com")
    project = client.post(
        "/projects", headers=owner_headers, json={"name": "Dashboard project"}
    ).json()
    site = client.post(
        f"/projects/{project['id']}/sites",
        headers=owner_headers,
        json={"name": "Main site"},
    )
    assert site.status_code == 201
    progress = client.post(
        f"/projects/{project['id']}/progress",
        headers=owner_headers,
        json={
            "progress_date": "2026-11-30",
            "planned_percent": "50",
            "actual_percent": "42.50",
            "work_description": "Reported actual progress.",
        },
    )
    assert progress.status_code == 201
    defect = client.post(
        f"/projects/{project['id']}/defects",
        headers=owner_headers,
        json={
            "title": "Open issue",
            "description": "A real persisted defect.",
            "severity": "high",
            "priority": "urgent",
        },
    )
    assert defect.status_code == 201

    stats = client.get("/dashboard/stats", headers=owner_headers)
    assert stats.status_code == 200
    stats_body = stats.json()
    assert stats_body["total_projects"] == 1
    assert stats_body["active_projects"] == 0
    assert stats_body["total_sites"] == 1
    assert stats_body["open_defects"] == 1
    assert stats_body["high_priority_defects"] == 1
    assert stats_body["overall_progress_percent"] == 42.5
    assert stats_body["progress_projects"] == [
        {
            "project_id": project["id"],
            "project_name": "Dashboard project",
            "actual_percent": "42.50",
            "progress_date": "2026-11-30",
        }
    ]
    assert len(stats_body["recent_activity"]) == 2
    assert {
        event["event_type"] for event in stats_body["recent_activity"]
    } == {"progress_updated", "created"}

    register(client, "dashboard-outsider@example.com")
    outsider_headers = login(client, "dashboard-outsider@example.com")
    empty_stats = client.get("/dashboard/stats", headers=outsider_headers)
    assert empty_stats.status_code == 200
    assert empty_stats.json()["total_projects"] == 0
    assert empty_stats.json()["total_sites"] == 0
    assert empty_stats.json()["overall_progress_percent"] is None

    owner = db_session.scalar(
        select(User).where(User.email == "dashboard-owner@example.com")
    )
    assert db_session.query(ProjectMember).filter_by(user_id=owner.id).count() == 1


def test_health_checks_database_and_cors_allows_project_delete(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "database": "ok"}

    preflight = client.options(
        "/admin/projects/1",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "DELETE",
        },
    )
    assert preflight.status_code == 200
    assert "DELETE" in preflight.headers["access-control-allow-methods"]
