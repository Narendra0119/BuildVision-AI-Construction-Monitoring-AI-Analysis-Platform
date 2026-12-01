from sqlalchemy import select

from app.core.security import verify_password
from app.db.models import (
    ProjectImageAnalysis,
    ProjectMedia,
    ProjectMember,
    Role,
    User,
)


def create_png(width=640, height=480):
    import cv2
    import numpy as np

    image = np.zeros((height, width, 3), dtype=np.uint8)
    image[::2, ::2] = 255
    return cv2.imencode(".png", image)[1].tobytes()


def register(client, email="person@example.com", password="correct-horse-42"):
    return client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "Test Person",
            "password": password,
        },
    )


def login(client, email="person@example.com", password="correct-horse-42"):
    response = client.post(
        "/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_registration_login_and_current_user(client, db_session):
    response = register(client, email="Person@Example.com")

    assert response.status_code == 201
    assert response.json()["email"] == "person@example.com"
    assert response.json()["roles"] == ["member"]
    stored_user = db_session.scalar(
        select(User).where(User.email == "person@example.com")
    )
    assert stored_user is not None
    assert stored_user.password_hash != "correct-horse-42"
    assert verify_password("correct-horse-42", stored_user.password_hash)

    token = login(client)
    current_user = client.get("/auth/me", headers=auth_headers(token))
    assert current_user.status_code == 200
    assert current_user.json()["email"] == "person@example.com"


def test_duplicate_registration_invalid_login_and_validation(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 409
    assert (
        client.post(
            "/auth/login",
            json={"email": "person@example.com", "password": "wrong-password"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/auth/register",
            json={
                "email": "not-an-email",
                "full_name": "Test",
                "password": "short",
            },
        ).status_code
        == 422
    )


def test_authentication_and_admin_role_guard(client, db_session):
    register(client)
    assert client.get("/auth/me").status_code == 401
    assert (
        client.get("/auth/me", headers=auth_headers("not-a-jwt")).status_code
        == 401
    )

    token = login(client)
    assert client.get("/admin/users", headers=auth_headers(token)).status_code == 403

    user = db_session.scalar(select(User).where(User.email == "person@example.com"))
    admin_role = db_session.scalar(select(Role).where(Role.name == "admin"))
    user.roles.append(admin_role)
    db_session.commit()
    assert client.get("/admin/users", headers=auth_headers(token)).status_code == 200


def test_project_and_site_access_is_limited_to_members(client, db_session):
    register(client)
    owner_token = login(client)
    project_response = client.post(
        "/projects",
        json={"name": "Tower A", "description": "Construction project"},
        headers=auth_headers(owner_token),
    )
    assert project_response.status_code == 201
    project_id = project_response.json()["id"]

    site_response = client.post(
        f"/projects/{project_id}/sites",
        json={"name": "North site", "location": "Block 4"},
        headers=auth_headers(owner_token),
    )
    assert site_response.status_code == 201
    assert len(
        client.get(
            f"/projects/{project_id}/sites", headers=auth_headers(owner_token)
        ).json()
    ) == 1

    register(client, email="outsider@example.com")
    outsider_token = login(client, email="outsider@example.com")
    assert (
        client.get(
            f"/projects/{project_id}/sites", headers=auth_headers(outsider_token)
        ).status_code
        == 404
    )

    member = db_session.scalar(
        select(User).where(User.email == "outsider@example.com")
    )
    db_session.add(
        ProjectMember(project_id=project_id, user_id=member.id, role="member")
    )
    db_session.commit()
    member_headers = auth_headers(outsider_token)
    assert (
        client.get(f"/projects/{project_id}/sites", headers=member_headers).status_code
        == 200
    )
    assert (
        client.post(
            f"/projects/{project_id}/sites",
            json={"name": "Restricted site"},
            headers=member_headers,
        ).status_code
        == 403
    )


def test_admin_project_management_crud_and_site_creation(client, db_session):
    register(client, email="admin@example.com")
    register(client, email="manager@example.com")
    admin = db_session.scalar(select(User).where(User.email == "admin@example.com"))
    manager = db_session.scalar(select(User).where(User.email == "manager@example.com"))
    admin_role = db_session.scalar(select(Role).where(Role.name == "admin"))
    admin.roles.append(admin_role)
    db_session.commit()
    headers = auth_headers(login(client, email="admin@example.com"))

    created = client.post(
        "/admin/projects",
        headers=headers,
        json={
            "name": "Riverside Tower",
            "description": "Mixed-use development",
            "project_manager_id": manager.id,
            "start_date": "2026-01-15",
            "end_date": "2027-01-15",
            "budget": "1250000.50",
            "status": "active",
        },
    )
    assert created.status_code == 201
    project = created.json()
    project_id = project["id"]
    assert project["project_manager_id"] == manager.id
    assert project["manager"]["full_name"] == "Test Person"
    assert project["budget"] == "1250000.50"
    assert project["status"] == "active"

    listed = client.get("/admin/projects", headers=headers)
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == project_id

    updated = client.patch(
        f"/admin/projects/{project_id}",
        headers=headers,
        json={
            "name": "Riverside Tower Phase 2",
            "budget": "1300000.00",
            "status": "on_hold",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Riverside Tower Phase 2"
    assert updated.json()["budget"] == "1300000.00"
    assert updated.json()["status"] == "on_hold"

    site = client.post(
        f"/admin/projects/{project_id}/sites",
        headers=headers,
        json={"name": "North worksite", "location": "Block 4"},
    )
    assert site.status_code == 201

    manager_headers = auth_headers(login(client, email="manager@example.com"))
    managed_projects = client.get("/projects", headers=manager_headers).json()
    assert [item["id"] for item in managed_projects] == [project_id]
    assert client.get(
        f"/projects/{project_id}/sites", headers=manager_headers
    ).status_code == 200
    manager_progress = client.post(
        f"/projects/{project_id}/progress",
        headers=manager_headers,
        json={
            "progress_date": "2026-11-30",
            "planned_percent": "35",
            "actual_percent": "32",
            "work_description": "Foundation inspection completed.",
        },
    )
    assert manager_progress.status_code == 201
    assert client.patch(
        f"/admin/projects/{project_id}",
        headers=manager_headers,
        json={"status": "completed"},
    ).status_code == 403
    assert client.delete(
        f"/admin/projects/{project_id}", headers=manager_headers
    ).status_code == 403

    details = client.get(f"/admin/projects/{project_id}", headers=headers)
    assert details.status_code == 200
    assert details.json()["sites"][0]["name"] == "North worksite"

    deleted = client.delete(f"/admin/projects/{project_id}", headers=headers)
    assert deleted.status_code == 204
    assert client.get(f"/admin/projects/{project_id}", headers=headers).status_code == 404


def test_project_management_permissions_and_validation(client, db_session):
    register(client, email="member@example.com")
    member_headers = auth_headers(login(client, email="member@example.com"))
    assert client.get("/admin/projects", headers=member_headers).status_code == 403
    assert (
        client.post(
            "/admin/projects",
            headers=member_headers,
            json={"name": "Restricted project"},
        ).status_code
        == 403
    )

    register(client, email="admin@example.com")
    admin = db_session.scalar(select(User).where(User.email == "admin@example.com"))
    admin_role = db_session.scalar(select(Role).where(Role.name == "admin"))
    admin.roles.append(admin_role)
    db_session.commit()
    admin_headers = auth_headers(login(client, email="admin@example.com"))

    invalid_cases = [
        {"name": "Bad dates", "start_date": "2026-12-01", "end_date": "2026-11-01"},
        {"name": "Bad budget", "budget": "-1.00"},
        {"name": "Bad status", "status": "unknown"},
        {"name": "Bad manager", "project_manager_id": 9999},
    ]
    for payload in invalid_cases:
        response = client.post(
            "/admin/projects", headers=admin_headers, json=payload
        )
        assert response.status_code == 422


def test_daily_progress_history_authorization_and_validation(client, db_session):
    register(client, email="owner@example.com")
    owner_headers = auth_headers(login(client, email="owner@example.com"))
    project_response = client.post(
        "/projects",
        headers=owner_headers,
        json={"name": "Progress Test Project"},
    )
    assert project_response.status_code == 201
    project_id = project_response.json()["id"]

    register(client, email="member@example.com")
    register(client, email="outsider@example.com")
    member = db_session.scalar(select(User).where(User.email == "member@example.com"))
    db_session.add(ProjectMember(project_id=project_id, user_id=member.id, role="member"))
    db_session.commit()
    member_headers = auth_headers(login(client, email="member@example.com"))
    outsider_headers = auth_headers(login(client, email="outsider@example.com"))

    payload = {
        "progress_date": "2026-11-30",
        "planned_percent": "42.00",
        "actual_percent": "38.50",
        "work_description": "Completed the level two concrete pour.",
        "completed_activities": ["Level two formwork", "Concrete pour"],
        "pending_activities": ["Curing inspection", "Level three reinforcement"],
    }
    created = client.post(
        f"/projects/{project_id}/progress",
        headers=member_headers,
        json=payload,
    )
    assert created.status_code == 201
    entry = created.json()
    assert entry["actual_percent"] == "38.50"
    assert entry["planned_percent"] == "42.00"
    assert entry["author"]["email"] == "member@example.com"
    assert entry["completed_activities"] == payload["completed_activities"]
    assert entry["pending_activities"] == payload["pending_activities"]
    assert entry["recorded_at"]

    history = client.get(
        f"/projects/{project_id}/progress", headers=owner_headers
    )
    assert history.status_code == 200
    assert history.json()[0]["id"] == entry["id"]
    assert client.get(
        f"/projects/{project_id}/progress", headers=outsider_headers
    ).status_code == 404
    assert client.post(
        f"/projects/{project_id}/progress",
        headers=outsider_headers,
        json=payload,
    ).status_code == 404

    invalid = client.post(
        f"/projects/{project_id}/progress",
        headers=owner_headers,
        json={**payload, "actual_percent": "100.01"},
    )
    assert invalid.status_code == 422


def test_private_project_media_upload_and_access(client, db_session, monkeypatch):
    from app.routers import media as media_router

    register(client, email="media-owner@example.com")
    owner_headers = auth_headers(login(client, email="media-owner@example.com"))
    project = client.post(
        "/projects",
        headers=owner_headers,
        json={"name": "Media Test Project"},
    ).json()
    site = client.post(
        f"/projects/{project['id']}/sites",
        headers=owner_headers,
        json={"name": "West site"},
    ).json()

    register(client, email="media-outsider@example.com")
    outsider_headers = auth_headers(login(client, email="media-outsider@example.com"))
    png_content = create_png()
    upload_response = {
        "public_id": "private/project/site/asset",
        "asset_id": "cloudinary-asset-id",
        "resource_type": "image",
        "version": 123,
        "format": "png",
        "bytes": len(png_content),
        "width": 1,
        "height": 1,
    }
    monkeypatch.setattr(
        media_router,
        "upload_private_media",
        lambda *_args, **_kwargs: upload_response,
    )

    uploaded = client.post(
        f"/projects/{project['id']}/media",
        params={"site_id": site["id"]},
        headers=owner_headers,
        files={"file": ("site.png", png_content, "image/png")},
    )
    assert uploaded.status_code == 201
    media = uploaded.json()
    assert media["site"] == {"id": site["id"], "name": "West site"}
    assert media["uploader"]["full_name"] == "Test Person"
    assert media["uploaded_by_id"] > 0
    assert media["uploaded_at"]
    assert "cloudinary_public_id" not in media
    analysis_response = client.get(
        f"/projects/{project['id']}/media/{media['id']}/analysis",
        headers=owner_headers,
    )
    assert analysis_response.status_code == 200
    analysis = analysis_response.json()
    assert analysis["status"] == "pending"
    assert analysis["quality_status"] == "acceptable"
    assert analysis["image_width"] == 640
    assert analysis["image_height"] == 480
    assert analysis["model_name"] is None
    assert analysis["model_version"] is None
    assert analysis["results"] == []
    assert "no validated" in analysis["status_message"]
    stored_analysis = db_session.query(ProjectImageAnalysis).one()
    assert stored_analysis.results == []

    listed = client.get(
        f"/projects/{project['id']}/media", headers=owner_headers
    )
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == media["id"]
    assert client.get(
        f"/projects/{project['id']}/media", headers=outsider_headers
    ).status_code == 404
    assert client.get(
        f"/projects/{project['id']}/media/{media['id']}/file",
        headers=outsider_headers,
    ).status_code == 404
    assert client.get(
        f"/projects/{project['id']}/media/{media['id']}/analysis",
        headers=outsider_headers,
    ).status_code == 404

    undecodable_image = client.post(
        f"/projects/{project['id']}/media",
        params={"site_id": site["id"]},
        headers=owner_headers,
        files={
            "file": (
                "broken.png",
                b"\x89PNG\r\n\x1a\n" + b"\x00" * 16,
                "image/png",
            )
        },
    )
    assert undecodable_image.status_code == 422
    assert db_session.query(ProjectMedia).count() == 1

    invalid_type = client.post(
        f"/projects/{project['id']}/media",
        params={"site_id": site["id"]},
        headers=owner_headers,
        files={"file": ("spoofed.jpg", png_content, "image/jpeg")},
    )
    assert invalid_type.status_code == 415

    import cloudinary.exceptions

    def cloudinary_failure(*_args, **_kwargs):
        raise cloudinary.exceptions.Error("storage failure")

    monkeypatch.setattr(media_router, "upload_private_media", cloudinary_failure)
    failed_upload = client.post(
        f"/projects/{project['id']}/media",
        params={"site_id": site["id"]},
        headers=owner_headers,
        files={"file": ("site.png", png_content, "image/png")},
    )
    assert failed_upload.status_code == 502
    assert db_session.query(ProjectMedia).count() == 1
    assert db_session.query(ProjectImageAnalysis).count() == 1


def test_private_project_media_size_and_site_validation(
    client, db_session, monkeypatch
):
    from app.routers import media as media_router

    register(client, email="media-limits@example.com")
    headers = auth_headers(login(client, email="media-limits@example.com"))
    project = client.post(
        "/projects",
        headers=headers,
        json={"name": "Media Limits Project"},
    ).json()
    site = client.post(
        f"/projects/{project['id']}/sites",
        headers=headers,
        json={"name": "Main site"},
    ).json()
    monkeypatch.setattr(media_router, "IMAGE_MAX_BYTES", 8)

    oversized = client.post(
        f"/projects/{project['id']}/media",
        params={"site_id": site["id"]},
        headers=headers,
        files={
            "file": (
                "oversized.png",
                b"\x89PNG\r\n\x1a\n" + b"0123456789",
                "image/png",
            )
        },
    )
    assert oversized.status_code == 413

    invalid_site = client.post(
        f"/projects/{project['id']}/media",
        params={"site_id": site["id"] + 1},
        headers=headers,
        files={"file": ("site.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert invalid_site.status_code == 404
    assert db_session.query(ProjectMedia).count() == 0
