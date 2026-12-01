import cv2
import numpy as np
from sqlalchemy import select

from app.db.models import (
    DefectHistory,
    ProjectDefect,
    ProjectMember,
    Role,
    User,
)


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


def test_defect_lifecycle_photos_comments_audit_and_admin_review(
    client, db_session, monkeypatch
):
    from app.routers import media as media_router

    register(client, "defect-owner@example.com")
    owner_headers = login(client, "defect-owner@example.com")
    project = client.post(
        "/projects", headers=owner_headers, json={"name": "Defect project"}
    ).json()
    site = client.post(
        f"/projects/{project['id']}/sites",
        headers=owner_headers,
        json={"name": "North worksite"},
    ).json()

    register(client, "defect-worker@example.com")
    worker = db_session.scalar(
        select(User).where(User.email == "defect-worker@example.com")
    )
    db_session.add(
        ProjectMember(project_id=project["id"], user_id=worker.id, role="member")
    )
    register(client, "defect-outsider@example.com")
    db_session.commit()
    worker_headers = login(client, "defect-worker@example.com")
    outsider_headers = login(client, "defect-outsider@example.com")

    image = np.zeros((480, 640, 3), dtype=np.uint8)
    image[::2, ::2] = 255
    photo_bytes = cv2.imencode(".png", image)[1].tobytes()
    monkeypatch.setattr(
        media_router,
        "upload_private_media",
        lambda *_args, **_kwargs: {
            "public_id": "defect-photo",
            "asset_id": "defect-photo-asset",
            "resource_type": "image",
            "version": 1,
            "format": "png",
            "width": 640,
            "height": 480,
        },
    )
    uploaded = client.post(
        f"/projects/{project['id']}/media",
        params={"site_id": site["id"]},
        headers=owner_headers,
        files={"file": ("support.png", photo_bytes, "image/png")},
    )
    assert uploaded.status_code == 201
    media_id = uploaded.json()["id"]

    created = client.post(
        f"/projects/{project['id']}/defects",
        headers=owner_headers,
        json={
            "title": "Damaged handrail",
            "description": "Handrail is visibly loose at the north stair.",
            "severity": "high",
            "priority": "urgent",
            "site_id": site["id"],
            "assigned_to_id": worker.id,
        },
    )
    assert created.status_code == 201, created.text
    defect = created.json()
    defect_id = defect["id"]
    assert defect["status"] == "open"
    assert defect["review_status"] == "pending"
    assert defect["assignee"]["id"] == worker.id
    attached = client.post(
        f"/projects/{project['id']}/defects/{defect_id}/photos",
        headers=worker_headers,
        json={"media_id": media_id},
    )
    assert attached.status_code == 201
    defect = attached.json()
    assert defect["photos"][0]["original_filename"] == "support.png"
    duplicate_photo = client.post(
        f"/projects/{project['id']}/defects/{defect_id}/photos",
        headers=owner_headers,
        json={"media_id": media_id},
    )
    assert duplicate_photo.status_code == 409
    assert len(
        client.get(
            f"/projects/{project['id']}/defects", headers=owner_headers
        ).json()
    ) == 1
    assert client.get(
        f"/projects/{project['id']}/defects/{defect_id}",
        headers=outsider_headers,
    ).status_code == 404

    comment = client.post(
        f"/projects/{project['id']}/defects/{defect_id}/comments",
        headers=worker_headers,
        json={"body": "Area isolated pending repair."},
    )
    assert comment.status_code == 201
    assert comment.json()["author"]["id"] == worker.id
    assert client.get(
        f"/projects/{project['id']}/defects/{defect_id}/comments",
        headers=owner_headers,
    ).json()[0]["body"] == "Area isolated pending repair."

    updated = client.patch(
        f"/projects/{project['id']}/defects/{defect_id}",
        headers=worker_headers,
        json={"status": "in_progress", "priority": "high"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"
    resolved = client.patch(
        f"/projects/{project['id']}/defects/{defect_id}",
        headers=owner_headers,
        json={"status": "resolved"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["resolved_at"] is not None
    assert client.get(
        f"/projects/{project['id']}/defects/{defect_id}/history",
        headers=owner_headers,
    ).json()[-1]["changes"]["status"]["to"] == "resolved"

    admin = db_session.scalar(
        select(User).where(User.email == "defect-owner@example.com")
    )
    admin_role = db_session.scalar(select(Role).where(Role.name == "admin"))
    admin.roles.append(admin_role)
    db_session.commit()
    admin_headers = login(client, "defect-owner@example.com")
    queue = client.get("/admin/defects", headers=admin_headers)
    assert queue.status_code == 200
    assert queue.json()[0]["id"] == defect_id
    reviewed = client.patch(
        f"/admin/defects/{defect_id}/review",
        headers=admin_headers,
        json={"review_status": "approved", "review_note": "Reviewed on site."},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["review_status"] == "approved"
    assert reviewed.json()["review_note"] == "Reviewed on site."
    assert client.get("/admin/defects", headers=admin_headers).json() == []
    assert any(
        item["event_type"] == "admin_reviewed"
        for item in client.get(
            f"/projects/{project['id']}/defects/{defect_id}/history",
            headers=owner_headers,
        ).json()
    )
    assert db_session.query(DefectHistory).filter_by(defect_id=defect_id).count() >= 6


def test_defect_creation_validates_project_photos_assignees_and_admin_access(
    client, db_session
):
    register(client, "defect-validation-owner@example.com")
    owner_headers = login(client, "defect-validation-owner@example.com")
    project = client.post(
        "/projects", headers=owner_headers, json={"name": "Validation project"}
    ).json()
    payload = {
        "title": "Unsecured opening",
        "description": "Opening is missing a cover.",
        "severity": "critical",
        "priority": "urgent",
    }

    register(client, "defect-validation-outsider@example.com")
    outsider_headers = login(client, "defect-validation-outsider@example.com")
    invalid_assignee = client.post(
        f"/projects/{project['id']}/defects",
        headers=owner_headers,
        json={**payload, "assigned_to_id": 99999},
    )
    assert invalid_assignee.status_code == 422
    invalid_photo = client.post(
        f"/projects/{project['id']}/defects",
        headers=owner_headers,
        json={**payload, "photo_media_ids": [99999]},
    )
    assert invalid_photo.status_code == 422
    assert client.get("/admin/defects", headers=outsider_headers).status_code == 403
    assert db_session.query(ProjectDefect).count() == 0
