# BuildVision AI

BuildVision AI is a construction progress monitoring platform planned around
site media, project information, and AI-assisted analysis.

The repository includes a FastAPI backend with MySQL persistence, database
migrations, authentication, role-based authorization, and basic project/site
management, alongside the Next.js frontend.

## Repository structure

```text
backend/
  app/
    core/       # Configuration and password/JWT security
    db/         # SQLAlchemy engine, models, and session
    routers/    # Authentication, project, progress, and media endpoints
    main.py     # FastAPI application entry point
  migrations/   # Alembic environment and schema revisions
  tests/        # Authentication and authorization workflow tests
  .env.example
  requirements.txt
frontend/
  app/          # Next.js App Router entry points
  .env.example
  package.json
.gitignore
README.md
```

## Admin dashboard

The frontend dashboard signs in through `POST /auth/login` and loads the
authenticated user, projects, and sites from the API. Configure
`NEXT_PUBLIC_API_BASE_URL` in `frontend/.env.local` and set `CORS_ORIGINS` in
`backend/.env` to a JSON array containing the frontend origin. The defaults
allow the local frontend at `http://localhost:3000` and
`http://127.0.0.1:3000`.

Project, site, latest reported progress, defect, and recent activity data are
loaded from authenticated APIs after sign-in. Dashboard statistics are
aggregated from persisted records only; missing progress is shown as
unavailable, not replaced with sample values. The **New project** action
submits to `POST /projects` and refreshes the live project list.

Administrators can manage projects at `/projects`. The page supports project
creation, editing, confirmed deletion, manager assignment, schedule and budget
updates, status changes, project details, and construction sites. Management
requests use the admin-only `/admin/projects` endpoints; assignable managers
must be active users. Project managers can view their assigned projects and
sites, but only administrators can change project records.

Run `alembic upgrade head` from `backend` after pulling the project-management,
progress, media, image-analysis, and defect changes to add their tables and
metadata to the MySQL schema. This also creates the API integration metadata
table.

Administrators can manage provider connections at `/admin/integrations`. The
page includes AI Vision, Cloudinary, BIM / IFC, Drone, and Email integrations.
The backend tests each HTTPS endpoint before it can persist a `connected`
status; a failed check is saved as `failed`, and disconnecting removes the
encrypted credentials. API keys and provider secrets are encrypted with
Fernet before being stored in MySQL and are never returned by the API. Set
`INTEGRATION_ENCRYPTION_KEY` in `backend/.env` to a generated Fernet key before
connecting providers:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep this key in the deployment secret manager and back it up securely.
Changing it makes previously stored integration credentials unreadable.

Project members, assigned managers, and administrators can open
`/projects/{project_id}/progress` to submit dated updates with planned and
actual percentages, work descriptions, completed and pending activities, and
view the timestamped, attributed progress history. Each report includes the
reporting user and a UTC recording timestamp; percentages are validated from
0 through 100. Project-level progress reports are immutable history entries.

Project members, assigned managers, and administrators can upload site photos
and videos at `/projects/{project_id}/media`. JPEG, PNG, and WebP images are
limited to 10 MB; MP4, MOV, and WebM videos are limited to 100 MB. Uploads are
validated against their filename, MIME type, and file signature, then stored as
authenticated Cloudinary assets. MySQL stores the project/site association,
uploader, original filename, timestamp, file size, and media metadata. File
previews are streamed through an authenticated API endpoint; Cloudinary
delivery URLs are not exposed to the browser. Deleting a project also removes
its Cloudinary media and will fail explicitly if Cloudinary is unavailable.
Configure `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and
`CLOUDINARY_API_SECRET` in `backend/.env` before enabling uploads. The media
gallery loads private files only when a user requests a preview.

Uploaded images are decoded and assessed with OpenCV for minimum dimensions and
sharpness. Quality warnings are recorded without claiming structural safety.
Each image receives a persisted analysis record, initially `pending`; no
detections, confidence scores, or model identity are fabricated when a
validated model is unavailable. Authorized project members, managers, and
administrators can review the record at
`GET /projects/{project_id}/media/{media_id}/analysis`. Detection results are
structured to store labels, confidence scores, and optional bounding boxes.
`app.image_analysis.ImageDetector` defines the adapter boundary for a future
YOLO implementation; connecting a model requires separate validation and
versioning before it can produce results.

Defects are tracked per project with severity, priority, workflow status,
optional site and responsible project participant, supporting photographs,
comments, and append-only change history. Upload photographs through the
project media endpoint, then attach their image media IDs when creating or
updating a defect. The `/defects` page connects this workflow to the API;
administrators also see the pending-review queue there. Authorized project
members, assigned managers, and admins
can create and manage defects, add comments/photos, and review their history.
Administrators have a separate pending-review queue and can approve or reject
records with a review note; review decisions are also recorded in defect
history.

## Prerequisites

- Node.js 20.9 or newer and npm
- Python 3.10 or newer
- MySQL 8 or compatible server
- A Cloudinary account for construction media uploads

## Run the frontend

From the project root:

```powershell
Set-Location .\frontend
npm install
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Run the backend

From the project root:

```powershell
Set-Location .\backend
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

## Database configuration

Start MySQL and create the `buildvision` database before launching the API.
Set `DATABASE_URL` in `backend/.env` to the connection URL for your local
MySQL instance. The checked-in example contains only a placeholder password;
replace it locally and never share or commit your credentials.
Set `JWT_SECRET_KEY` to a unique random value of at least 32 characters and
`ACCESS_TOKEN_EXPIRE_MINUTES` to the desired access-token lifetime. The SQLAlchemy
engine uses connection pre-ping.

Do not commit `.env` or `.env.local` files. Replace placeholder values locally
and use your deployment platform's secret manager for production credentials.

In MySQL Workbench or a MySQL client, create the database and ensure the account
in `DATABASE_URL` has access:

```sql
CREATE DATABASE IF NOT EXISTS buildvision
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

After editing `backend/.env`, from the project root run migrations and start
the API:

```powershell
Set-Location .\backend
.\.venv\Scripts\Activate.ps1
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

The API health endpoint is available at [http://localhost:8000/health](http://localhost:8000/health)
and interactive API documentation at [http://localhost:8000/docs](http://localhost:8000/docs).

Newly registered users receive the `member` role. Promote trusted accounts to
the `admin` role through an approved administrative database process; public
registration never accepts a role. Project owners can create sites, and project
members can view their project sites.

`GET /health` checks the database connection and returns HTTP 503 when MySQL is
unavailable. The OpenAPI docs are at `http://localhost:8000/docs`.

Set the Cloudinary credentials from your Cloudinary console in `backend/.env`.
The `.env.example` contains blank placeholders only. Keep the API secret on the
backend and do not expose Cloudinary delivery URLs or credentials to the
frontend.

## API and tests

- `POST /auth/register` and `POST /auth/login`
- `GET /auth/me` and `GET /admin/users` (admin role required)
- `GET /dashboard/stats` (authenticated, scoped to accessible projects)
- `GET`/`POST /projects` and `GET`/`POST /projects/{project_id}/sites`
- `GET /projects/{project_id}/participants` (active project users)
- Admin-only `GET`/`POST /admin/projects`
- Admin-only `GET`/`PATCH`/`DELETE /admin/projects/{project_id}`
- Admin-only `POST /admin/projects/{project_id}/sites`
- Admin-only `GET /admin/integrations`
- Admin-only `POST /admin/integrations/{integration_key}/test`
- Admin-only `PUT /admin/integrations/{integration_key}` (validates before saving)
- Admin-only `POST /admin/integrations/{integration_key}/disconnect`
- `GET`/`POST /projects/{project_id}/progress` (project members, assigned managers, and admins)
- `GET`/`POST /projects/{project_id}/media` (project members, assigned managers, and admins)
- `GET /projects/{project_id}/media/{media_id}/analysis` (project members, assigned managers, and admins)
- `GET`/`POST /projects/{project_id}/defects` (project members, assigned managers, and admins)
- `GET`/`PATCH /projects/{project_id}/defects/{defect_id}` (project members, assigned managers, and admins)
- `POST /projects/{project_id}/defects/{defect_id}/photos` (attach an uploaded project image)
- `GET`/`POST /projects/{project_id}/defects/{defect_id}/comments`
- `GET /projects/{project_id}/defects/{defect_id}/history`
- Admin-only `GET /admin/defects` and `PATCH /admin/defects/{defect_id}/review`
- `GET /projects/{project_id}/media/{media_id}/file` (authenticated private-media stream)
- Admin-only `GET /admin/users` for project manager assignment

Login returns a bearer JWT. Include it as `Authorization: Bearer <token>` on
protected requests. From `backend`, run the workflow tests with:

```powershell
pytest
```
