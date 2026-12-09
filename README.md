# BugTrack AI — Issue & Bug Tracking Platform

BugTrack AI is a multi-tenant, role-based issue and bug tracking web application built with Django REST Framework, PostgreSQL, React, TypeScript, and Tailwind CSS.

It delivers end-to-end authentication, project workspaces, project-scoped membership management, issue lifecycle tracking with validated state transitions, plain-text comments, protected file attachments, and an immutable chronological audit timeline.

---

## 1. Key Features (Implemented)

- **Authentication & Session Security**
  - Email/password registration, login, profile updates, and logout with token blacklisting.
  - In-memory JWT access token (`Bearer`) combined with an `HTTP-only`, `SameSite=Strict` refresh cookie (`Path=/api/v1/auth/`).
  - Double-submit CSRF protection (`X-CSRFToken`) on mutating API calls.
  - Concurrency-safe Axios single-promise 401 refresh queue and silent session restoration on page refresh.
- **Multi-Tenant Projects & Membership (`ADMIN`, `DEVELOPER`, `REPORTER`)**
  - Project CRUD with immutable uppercase keys (`2–10` letters, e.g., `CORE`) and sequential issue-key generation (`CORE-1`, `CORE-2`, ...) protected by row-level locking (`SELECT FOR UPDATE`).
  - Project-specific issue count summaries computed via lightweight paginated count queries.
  - Add existing registered users by email, update roles, and remove members, with last-admin protection enforced on the backend.
- **Issue Lifecycle Management**
  - Server-side paginated listing (`page_size=20`), full-text search across `title`, `description`, and `issue_key`, multi-criteria filtering (`status`, `priority`, `severity`, `category`, `assignee_id`), and sorting (`created_at`, `updated_at`, `priority`, `status`, `title`, `issue_key`).
  - Validated state machine (`OPEN` ↔ `IN_PROGRESS` ↔ `RESOLVED` ↔ `CLOSED`, with `CLOSED` issues requiring reopening to `OPEN` before resuming work).
  - Strict role-based modification rules (`ADMIN` and `DEVELOPER` manage all fields and transitions; `REPORTER` can create issues and edit only the `title` and `description` of their own `OPEN` issues).
- **Collaboration & Audit Trail**
  - Plain-text comments with chronological ordering, author-only editing, and author-or-admin deletion.
  - Protected attachment uploads (extension, MIME, size, and magic-byte validation), authenticated binary blob downloads, and atomic cleanup on delete.
  - Read-only chronological `IssueHistory` timeline recording creations, field/status changes, comments, and attachment actions.

---

## 2. Technology Stack

- **Backend:** Python 3.10+, Django 5.1, Django REST Framework, `djangorestframework-simplejwt`, `django-cors-headers`, `django-environ`
- **Database:** PostgreSQL 16 (with `psycopg2-binary`)
- **Frontend:** React 18, TypeScript 5.4 (`strict: true`), Vite 5, Tailwind CSS 3.4, React Router v6, Axios, Lucide React
- **Testing:** `pytest` & `pytest-django` (backend API, RBAC, concurrency, and storage tests)

---

## 3. Architecture Overview

BugTrack AI is organized as a **Modular Monolith** with a decoupled React SPA:

```text
BugTracker/
├── backend/
│   ├── config/
│   │   ├── settings/         # base.py, development.py, production.py
│   │   └── urls.py           # Versioned /api/v1/ root router
│   ├── apps/
│   │   ├── common/           # UUID/timestamp models, exception handler, pagination, file storage
│   │   ├── users/            # Custom User model, cookie-backed JWT auth & profile APIs
│   │   ├── projects/         # Projects, memberships, project RBAC, sequential issue keys
│   │   ├── issues/           # Issues, state machine, comments, attachments, audit history
│   │   ├── analytics/        # Reserved for future analytics endpoints
│   │   ├── ai_assistant/     # Reserved for future AI similarity/classification
│   │   └── github_sync/      # Reserved for future GitHub issue sync
│   ├── .env.example
│   ├── manage.py
│   ├── pytest.ini
│   ├── requirements.txt
│   └── requirements-dev.txt
└── frontend/
    ├── src/
    │   ├── components/       # Reusable UI primitives (common/) & Sidebar/Header/Breadcrumbs
    │   ├── context/          # AuthContext (session bootstrap, login/register/logout)
    │   ├── features/         # auth/, projects/, issues/
    │   ├── layouts/          # AppLayout (light SaaS shell) & AuthLayout
    │   ├── routes/           # AppRoutes & ProtectedRoute
    │   ├── services/         # Axios apiClient, tokenStore, and typed API modules
    │   ├── types/            # Domain & API TypeScript interfaces
    │   └── utils/            # Error extraction, CSRF helpers, permissions, formatters
    ├── .env.example
    ├── package.json
    ├── tailwind.config.js
    └── vite.config.ts        # Proxies /api/* to http://127.0.0.1:8000 in dev
```

---

## 4. Prerequisites

- **Python:** 3.10 or higher
- **Node.js:** 18 or higher (with `npm`)
- **PostgreSQL:** 16.x running locally (Docker is **not** required; an optional `backend/docker-compose.yml` exists for convenience)

---

## 5. Local Setup & Running the Application

### Step 1: PostgreSQL Database Setup

Create the PostgreSQL user and database locally (using `psql` or pgAdmin):

```sql
CREATE USER bugtrack_user WITH PASSWORD 'your_local_password';
CREATE DATABASE bugtrack_db OWNER bugtrack_user;
-- Required so pytest-django can create/manage test_bugtrack_db:
ALTER ROLE bugtrack_user CREATEDB;
```

*(Alternatively, pre-create `test_bugtrack_db` owned by `bugtrack_user` if you do not grant `CREATEDB`.)*

### Step 2: Backend Environment & Migrations

```bash
cd backend
python -m venv venv

# Activate virtual environment:
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Linux / macOS:
source venv/bin/activate

pip install -r requirements-dev.txt
```

Copy `backend/.env.example` to `backend/.env` and update `DATABASE_URL` and keys for your local setup:

```bash
cp .env.example .env
```

Apply database migrations and run Django system checks:

```bash
python manage.py check
python manage.py migrate
```

Start the backend development server:

```bash
python manage.py runserver 127.0.0.1:8000
```

### Step 3: Frontend Environment & Startup

In a second terminal:

```bash
cd frontend
npm install
```

*(Optional)* Copy `frontend/.env.example` to `frontend/.env.local` if you need a custom `VITE_API_BASE_URL` (defaults to `/api/v1` via Vite's dev proxy to `http://127.0.0.1:8000`).

Start the frontend development server:

```bash
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173) (or `http://localhost:5173`) in your browser.

---

## 6. Test & Build Commands

### Backend Tests (PostgreSQL)

Run the full automated `pytest` suite from inside `backend/`:

```bash
cd backend
pytest -v
```

Verify migration consistency and Django configuration:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
```

### Frontend Production Build

TypeScript (`tsc -b` with strict mode & unused symbol checks) and Vite bundling:

```bash
cd frontend
npm run build
```

---

## 7. API Overview (`/api/v1`)

| Area | Endpoint | Purpose |
| :--- | :--- | :--- |
| **Auth** | `GET /auth/csrf/` | Issues Django `csrftoken` cookie |
| | `POST /auth/register/`, `POST /auth/login/` | Returns `user` + `access_token`; sets `HTTP-only` `refresh_token` cookie |
| | `POST /auth/refresh/` | Exchanges refresh cookie for new `access_token` (with token rotation) |
| | `POST /auth/logout/` | Blacklists refresh token & clears cookie |
| | `GET` / `PATCH /auth/me/` | Retrieve or update authenticated user profile |
| **Projects** | `GET` / `POST /projects/` | List accessible projects / create project (auto-assigns `ADMIN`) |
| | `GET` / `PATCH` / `DELETE /projects/{id}/` | Retrieve detail (members), update / cascade-delete (`ADMIN` only) |
| **Members** | `GET` / `POST /projects/{id}/members/` | List members / add existing registered user by email (`ADMIN` only) |
| | `GET` / `PATCH` / `DELETE /projects/{id}/members/{user_id}/` | Detail / change role / remove member (`ADMIN` only, last-admin guarded) |
| **Issues** | `GET` / `POST /projects/{id}/issues/` | Paginated, filtered, searchable, sortable issue list / create issue |
| | `GET` / `PATCH /projects/{id}/issues/{issue_id}/` | Issue detail / RBAC-enforced partial update & status transition |
| | `GET /projects/{id}/issues/{issue_id}/history/` | Read-only chronological `IssueHistory` audit events |
| **Comments** | `GET` / `POST /projects/{id}/issues/{issue_id}/comments/` | Paginated plain-text comments / add comment |
| | `PATCH` / `DELETE .../comments/{comment_id}/` | Edit (author only) / delete (author or `ADMIN`) |
| **Attachments** | `GET` / `POST /projects/{id}/issues/{issue_id}/attachments/` | List metadata / multipart upload (10 MB max) |
| | `DELETE .../attachments/{attachment_id}/` | Delete file & metadata (uploader or `ADMIN`) |
| | `GET .../attachments/{attachment_id}/download/` | Authenticated binary `FileResponse` download |

---

## 8. Authentication, RBAC & Attachment Security

- **Token & Cookie Model:** Access tokens live exclusively in JavaScript module memory (`tokenStore.ts`) and are never written to `localStorage` or `sessionStorage`. Refresh tokens are stored in `HTTP-only`, `SameSite=Strict` cookies scoped to `/api/v1/auth/` with rotation and blacklisting enabled.
- **Role Model (Project-Scoped):** Roles belong to `ProjectMembership`, not global user accounts (`User`):
  - **`ADMIN`**: Full control over project settings, deletion, member additions/removals/role changes (subject to last-admin guard), issues, comments, and attachments.
  - **`DEVELOPER`**: View members; create, assign, and update issues (all fields and valid status transitions); comment and attach files; edit/delete own comments and delete own attachments.
  - **`REPORTER`**: View members; create issues; edit **only** the `title` and `description` of issues they personally reported while status is `OPEN`; comment and attach files; edit/delete own comments and delete own attachments.
- **Attachment Restrictions (`apps/common/storage.py`):**
  - Maximum file size: **10 MB** (`MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024`), empty files rejected.
  - Allowed MIME types and extensions: `image/png` (`.png`), `image/jpeg` (`.jpg`, `.jpeg`), `image/webp` (`.webp`), `application/pdf` (`.pdf`), `text/plain` (`.txt`), `application/json` (`.json`), `text/csv` (`.csv`).
  - Deep inspection rejects known executable signatures (`MZ`, `\x7fELF`, Mach-O headers, `#!`) and validates magic bytes even if renamed, storing files outside static media under UUID filenames with authenticated blob downloads.

---

## 9. Known Limitations

- **Unimplemented Future Modules:** `analytics`, `ai_assistant`, and `github_sync` Django apps are structural placeholders without active API views or UI pages yet (no AI classification/duplicate search or Kanban board is included in this release).
- **Adding Members Requires Existing Accounts:** Adding a team member looks up an already-registered BugTrack AI user by email; email invitations for unregistered users are not implemented.
- **Issue Key Ordering:** Sorting by `issue_key` uses database string ordering on `CharField` (e.g., `CORE-1`, `CORE-10`, `CORE-2`).
- **Frontend Linting & Unit Runner:** `frontend/package.json` defines a `lint` script requiring `eslint`, which is not installed in `devDependencies`; Vitest/React Testing Library are not installed. Type checking and unused-symbol enforcement run via `tsc -b`.
- **Production Deployment Notes:** `config.settings.production` enforces `DEBUG = False`, `SECURE_PROXY_SSL_HEADER`, `JWT_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, `SESSION_COOKIE_SECURE = True`, and HSTS, requiring non-default `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS` values.

---

## 10. Production Deployment Guide ($0 Tier: Cloudflare Pages + Render + Neon + Supabase Storage)

BugTrack AI is configured for a **$0-cost production deployment** using same-origin API proxying so `HttpOnly`, `SameSite=Strict` JWT refresh cookies and CSRF protection remain strictly first-party:

```text
Browser (https://<app>.pages.dev)
  ├── Static SPA assets & routes ──▶ Cloudflare Pages (dist/ + _routes.json SPA fallback)
  └── /api/* requests (same-origin) ─▶ Cloudflare Pages Function (functions/api/[[path]].ts)
                                            │ forwards Origin, Cookie, X-CSRFToken, Bearer JWT,
                                            │ multipart uploads, and multi-Set-Cookie headers
                                            ▼
                                      Render Web Service (Django + Gunicorn + WhiteNoise)
                                        ├── PostgreSQL ──▶ Neon Serverless PostgreSQL
                                        └── Attachments ─▶ Supabase Storage Private Bucket (S3-compatible boto3)
```

### A. Neon PostgreSQL Setup
1. Create a free Neon project and database (e.g., `bugtrack_db`).
2. Copy the pooled or direct PostgreSQL connection string (`postgres://...?sslmode=require`).
3. Django keeps `CONN_MAX_AGE=60` and `CONN_HEALTH_CHECKS=True` so sleeping Neon compute instances reconnect automatically.

### B. Supabase Storage Setup (S3-Compatible Private Bucket)
1. Create a **private** Supabase Storage bucket named `bugtrack-ai-attachments` (keep **Public bucket** disabled).
2. In Supabase Project Settings → Storage → S3 Access Keys, create an S3 Access Key ID and Secret Access Key, and note your S3 Endpoint URL (`https://<project_ref>.supabase.co/storage/v1/s3`) and S3 Region.
3. Attachments are uploaded through Django with UUID object keys (`<project_id>/<uuid>.<ext>`), no public ACLs, and streamed back only to authenticated project members via `AttachmentDownloadView`.
4. **Security note:** Supabase S3 credentials bypass Storage RLS, so all authorization and project-membership checks remain strictly enforced in Django.

### C. Render Backend Service (`backend/`)
- **Root Directory:** `backend`
- **Python Version:** Set `PYTHON_VERSION=3.10.11` (or `3.11.x`)
- **Build Command:**
  ```bash
  pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate --noinput
  ```
- **Start Command:**
  ```bash
  gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60
  ```
- **Required Render Environment Variables (Names Only):**
  - `DJANGO_SETTINGS_MODULE` (`config.settings.production`)
  - `DJANGO_SECRET_KEY` (strong random key)
  - `DJANGO_DEBUG` (`False`)
  - `DJANGO_ALLOWED_HOSTS` (e.g. `<your-service>.onrender.com`)
  - `DATABASE_URL` (Neon PostgreSQL connection URL)
  - `CORS_ALLOWED_ORIGINS` (`https://<your-app>.pages.dev`)
  - `CSRF_TRUSTED_ORIGINS` (`https://<your-app>.pages.dev`)
  - `JWT_COOKIE_SAMESITE` (`Strict`)
  - `CSRF_COOKIE_SAMESITE` (`Lax`)
  - `DJANGO_SECURE_SSL_REDIRECT` (`True`)
  - `ATTACHMENT_STORAGE_BACKEND` (`supabase_s3`)
  - `SUPABASE_S3_BUCKET_NAME` (`bugtrack-ai-attachments`)
  - `SUPABASE_S3_ENDPOINT_URL` (`https://<project_ref>.supabase.co/storage/v1/s3`)
  - `SUPABASE_S3_REGION` (e.g. `us-east-1`)
  - `SUPABASE_S3_ACCESS_KEY_ID`
  - `SUPABASE_S3_SECRET_ACCESS_KEY`
  - `GITHUB_ENCRYPTION_KEY` (generated Fernet key)
  - `PYTHON_VERSION` (`3.10.11`)

### D. Cloudflare Pages Frontend + Functions Proxy (`frontend/`)
- **Root Directory:** `frontend`
- **Framework Preset:** `Vite`
- **Build Command:** `npm run build`
- **Build Output Directory:** `dist`
- **Pages Environment Variables (Names Only):**
  - `VITE_API_BASE_URL` = `/api/v1` (keeps browser calls same-origin)
  - `BACKEND_ORIGIN` = `https://<your-service>.onrender.com` (read server-side by `functions/api/[[path]].ts`; no trailing slash)
  - `NODE_VERSION` = `20` (or `22` / `24`)
- **Routing Behavior:**
  - `frontend/public/_routes.json` restricts Functions execution strictly to `/api/*`, preserving static asset delivery and SPA fallback (`index.html`) without wasting Functions quota.

### E. Free-Tier Limitations
- **Render Free Web Service:** Spins down after 15 minutes of inactivity (~30–50s cold start on first wake-up) and provides 512 MB RAM (keep `--workers 2` or `--workers 1` if memory headroom is tight with `scikit-learn`/`numpy`).
- **Neon Free Tier:** Compute auto-suspends after ~5 minutes of inactivity (~0.5–2s wake-up query latency).
- **Cloudflare Pages Functions:** 100,000 requests/day on the free plan (`_routes.json` limits invocations to `/api/*` API traffic only).
- **Supabase Free Tier:** 1 GB file storage and 2 GB/month cached/uncached egress; project databases pause after 7 days of inactivity unless active.

