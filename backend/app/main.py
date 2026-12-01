from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import User
from app.db.session import get_db
from app.dependencies import require_roles
from app.routers import (
    admin_projects,
    integrations,
    auth,
    dashboard,
    defects,
    media,
    progress,
    projects,
)
from app.routers.auth import serialize_user
from app.schemas import UserRead


app = FastAPI(title=settings.app_name)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(admin_projects.router)
app.include_router(integrations.router)
app.include_router(progress.router)
app.include_router(media.router)
app.include_router(defects.router)
app.include_router(defects.admin_router)
app.include_router(dashboard.router)


@app.get("/health", tags=["health"])
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection is unavailable",
        ) from exc
    return {"status": "ok", "database": "ok"}


@app.get("/admin/users", response_model=list[UserRead], tags=["administration"])
def list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> list[UserRead]:
    users = db.scalars(select(User).order_by(User.id)).all()
    return [serialize_user(user) for user in users]
