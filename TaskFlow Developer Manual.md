# TaskFlow Developer Manual

**Architecture, Setup, Security, and Operations Reference**

**Tech Stack:** Python 3.12+ · Flask · SQLAlchemy · PostgreSQL / SQLite · Jinja2 / Bootstrap · Gunicorn · Pytest

## Table of Contents

1. [System Architecture & Directory Structure](#1-system-architecture--directory-structure)  
2. [Local Development Setup](#2-local-development-setup)  
3. [Environment Variables](#3-environment-variables)  
4. [Database Schema & ER Diagram](#4-database-schema--er-diagram)  
5. [Authentication, Security & RBAC](#5-authentication-security--rbac)  
6. [API / Route Reference](#6-api--route-reference)  
7. [Deployment, CI/CD & Maintenance](#7-deployment-cicd--maintenance)

---

## 1\. System Architecture & Directory Structure

### Architectural Pattern

TaskFlow follows a strict **Layered Service-Oriented Monolith** built on the Flask Application Factory pattern (`create_app()`). Multi-tenancy is enforced via **shared-schema logical isolation**, where every tenant-scoped query filters explicitly by `organization_id`.

```
HTTP Request ──► Blueprints (Routes & Forms) ──► Service Layer (Business Rules & Transactions) ──► SQLAlchemy Models ──► PostgreSQL
```

* **Blueprints (`app/blueprints/`):** Thin HTTP controllers responsible for request parsing, CSRF/WTForms validation, RBAC decorator checks, and returning Jinja2 templates or JSON responses. No business rules or multi-step database mutations live in routes.  
* **Service Layer (`app/services/`):** Encapsulates all domain invariants, cascading deadline clamping, acceptance handshakes, recognition point ledger calculations, token hashing, and atomic `db.session.commit()` boundaries.  
* **Models (`app/models/`):** SQLAlchemy declarative models enforcing database-level check constraints, foreign key cascades/restrictions, and unique indexes.  
* **Utils (`app/utils/`):** Cross-cutting decorators (`@role_required`), security helpers, and template context processors (white-label theme injection).

### Directory Tree

```
taskflow/
├── .github/
│   └── workflows/
│       └── ci.yml                  # Automated Pytest & linting pipeline on push/PR
├── app/
│   ├── __init__.py                 # Application factory, blueprint registration, global hooks & headers
│   ├── cli.py                      # Custom Flask CLI commands (init-db, seed-dev, send-digest, create-tenant)
│   ├── extensions.py               # Unbound Flask extensions (db, migrate, login_manager, csrf)
│   ├── blueprints/
│   │   ├── admin/                  # Workspace white-label settings, invite codes, user lifecycle, project purge
│   │   ├── analytics/              # Lead & Super Admin delivery metrics and workload reporting
│   │   ├── auth/                   # Login, invite/SaaS signup, logout, dashboard overview, digest ack
│   │   ├── board/                  # Kanban task CRUD, AJAX drag-and-drop move, handshakes, blockers, extensions
│   │   ├── calendar/               # Monthly schedule view and tokenized RFC 5545 .ics calendar feed
│   │   ├── portal/                 # Unauthenticated, read-only tokenized client progress portal
│   │   └── projects/               # Project CRUD, board view, templates, archive/unarchive, share link controls
│   ├── models/
│   │   ├── __init__.py             # Central model exports
│   │   ├── audit_log.py            # Immutable governance and change audit trail
│   │   ├── organization.py         # Organization (tenant), OrganizationSettings, InviteCode
│   │   ├── project.py              # Project, ProjectTemplate, ProjectShareLink
│   │   ├── recognition.py          # PointLedger (idempotent monthly recognition scoring)
│   │   ├── task.py                 # Task (2-tier self-referential), TaskBlocker, DeadlineExtension, TaskComment
│   │   └── user.py                 # User model, password verification, Flask-Login UserMixin, role helpers
│   ├── services/
│   │   ├── analytics_service.py    # On-time rate, blocker turnaround, and team workload aggregations
│   │   ├── calendar_service.py     # SHA-256 .ics token rotation and RFC 5545 VEVENT serialization
│   │   ├── digest_service.py       # Role-scoped daily operational pulse buckets & plain-text formatter
│   │   ├── recognition_service.py  # Point calculation, internal vs. client-blocked extension logic, tier upgrades
│   │   ├── share_service.py        # Client portal token generation, rotation, revocation, and data redaction
│   │   └── task_service.py         # Cascading date caps, 2-tier limit, handshakes, blockers, optimistic concurrency
│   ├── templates/                  # Jinja2 templates extending base.html with CSS custom properties
│   └── utils/
│       └── decorators.py           # @role_required(*allowed_roles) enforcement decorator
├── migrations/                     # Alembic / Flask-Migrate schema migration scripts
├── tests/
│   ├── conftest.py                 # Isolated Pytest app, test client, and transactional DB fixtures
│   ├── test_models_phase1.py       # Schema constraints, /health, cascade/restrict rules, point idempotency
│   ├── test_auth_and_admin_phase2.py # Open-redirect, private vs. saas mode, session eviction, RBAC, CLI tests
│   ├── test_kanban_and_governance_phase3.py # Cascading dates, handshakes, blockers, 409 concurrency, handover
│   ├── test_phase4_services.py     # Recognition engine, .ics feed isolation, daily digest scoping
│   └── test_phase5_portal_and_analytics.py # Portal redaction/rotation/revocation & analytics tenant isolation
├── config.py                       # Environment-driven configuration classes (Development, Testing, Production)
├── requirements.txt                # Pinned Python dependencies
└── run.py                          # WSGI entry point for local dev and Gunicorn
```

---

## 2\. Local Development Setup

### Prerequisites

* **Python:** 3.12 or higher  
* **Database:** SQLite (zero-config local default) or PostgreSQL 15+  
* **Git** & a POSIX/Bash-compatible terminal (Git Bash on Windows, Terminal on macOS/Linux)

### Step-by-Step Installation

1. **Clone the Repository & Create a Virtual Environment:**

```sh
git clone <your-repo-url> taskflow
cd taskflow
python -m venv .venv
```

2. **Activate the Virtual Environment:**

   * **Windows (Git Bash):**

```sh
source .venv/Scripts/activate
```

   * **macOS / Linux:**

```sh
source .venv/bin/activate
```

3. **Install Dependencies:**

```sh
pip install --upgrade pip
pip install -r requirements.txt
```

4. **Configure Local Environment Variables:** Create a `.env` file in the project root (see [Section 3](#3-environment-variables)):

```sh
cat << 'EOF' > .env
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=local-dev-secret-key-change-me
DATABASE_URL=sqlite:///taskflow.db
TENANCY_MODE=private
EOF
```

5. **Initialize & Seed the Database:**

```sh
flask init-db
flask seed-dev
```

   *Seeded Development Accounts (Password for all: `TaskFlowDev123!`):*

   * **Tenant A (`Aurelia Studio`):** `admin@aurelia.dev` (`super_admin`), `lead@aurelia.dev` (`project_lead`), `joey@aurelia.dev` (`member`), `iris@aurelia.dev` (`member`)  
   * **Tenant B (`Northstar Logistics`):** `admin@northstar.dev` (`super_admin`) — used for cross-tenant isolation testing  
6. **Run the Development Server & Test Suite:**

```sh
# Start local server at http://127.0.0.1:5000
flask run

# Execute full automated test suite
pytest -v
```

---

## 3\. Environment Variables

TaskFlow reads configuration from environment variables (loaded automatically from `.env` in local development via `python-dotenv`). Never commit `.env` to version control.

| Key | Required | Example Value | Description |
| :---- | :---- | :---- | :---- |
| `FLASK_APP` | Yes | `run.py` | Entry point module exposing the Flask `app` instance. |
| `FLASK_ENV` | Yes | `production` | Runtime environment (`development`, `testing`, or `production`). Controls cookie security and debug behavior. |
| `SECRET_KEY` | Yes | `9f8e7d6c5b4a3f2e1d0c9b8a7f6e5d4c` | Cryptographic key (32+ chars) used to sign session cookies and Flask-WTF CSRF tokens. |
| `DATABASE_URL` | Yes | `postgresql://user:pass@host:5432/taskflow` | SQLAlchemy connection URI. Automatically normalizes legacy `postgres://` prefixes to `postgresql://`. Defaults to `sqlite:///taskflow.db` locally. |
| `TENANCY_MODE` | Yes | `private` | Controls organization onboarding: `private` (invite-code signup \+ CLI tenant provisioning only) or `saas` (allows self-serve workspace creation at `/signup`). |
| `SESSION_COOKIE_SECURE` | Prod | `True` | Enforces HTTPS-only transmission for session cookies in production. |

---

## 4\. Database Schema & ER Diagram

TaskFlow uses **11 core relational tables** designed around strict foreign-key integrity, composite tenant scoping, and database-level check constraints.

### Entity-Relationship Diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--|| ORGANIZATION_SETTINGS : "has settings"
    ORGANIZATIONS ||--o{ USERS : "employs"
    ORGANIZATIONS ||--o{ INVITE_CODES : "issues"
    ORGANIZATIONS ||--o{ PROJECT_TEMPLATES : "owns"
    ORGANIZATIONS ||--o{ PROJECTS : "scopes"
    ORGANIZATIONS ||--o{ POINT_LEDGERS : "tracks"
    ORGANIZATIONS ||--o{ AUDIT_LOGS : "audits"

    USERS ||--o{ PROJECTS : "leads (RESTRICT)"
    USERS ||--o{ TASKS : "assigned / created"
    USERS ||--o{ POINT_LEDGERS : "earns"
    USERS ||--o{ INVITE_CODES : "generates"
    USERS ||--o{ TASK_BLOCKERS : "raises / resolves"
    USERS ||--o{ DEADLINE_EXTENSIONS : "requests / approves"
    USERS ||--o{ TASK_COMMENTS : "authors"

    PROJECTS ||--o{ TASKS : "contains"
    PROJECTS ||--o{ PROJECT_SHARE_LINKS : "shares via token"

    TASKS ||--o{ TASKS : "parent_task_id (max 2 tiers)"
    TASKS ||--o{ TASK_BLOCKERS : "flagged by"
    TASKS ||--o{ DEADLINE_EXTENSIONS : "extended by"
    TASKS ||--o{ TASK_COMMENTS : "discussed in"
    TASKS ||--o| POINT_LEDGERS : "awards once (UNIQUE)"

    ORGANIZATIONS {
        int id PK
        string name
        string slug UK
        boolean is_active
        datetime created_at
    }

    ORGANIZATION_SETTINGS {
        int id PK
        int organization_id FK,UK
        string brand_name
        string logo_url
        string theme_preset
        int pending_sla_hours
        boolean allow_client_share_links
        boolean recognition_enabled
        string recognition_cadence
        string daily_digest_mode
    }

    USERS {
        int id PK
        int organization_id FK
        string email UK
        string password_hash
        string full_name
        string role
        string specialty_tag
        boolean is_active
        string current_tier
        string ics_token_hash
        date last_digest_seen_date
    }

    INVITE_CODES {
        int id PK
        int organization_id FK
        int created_by_id FK
        string code_hash UK
        string assigned_role
        int max_uses
        int use_count
        datetime expires_at
    }

    PROJECTS {
        int id PK
        int organization_id FK
        int lead_id FK
        string title
        text description
        string status
        date est_completion_date
    }

    PROJECT_TEMPLATES {
        int id PK
        int organization_id FK
        int created_by_id FK
        string name
        json template_payload
    }

    PROJECT_SHARE_LINKS {
        int id PK
        int project_id FK
        int created_by_id FK
        string token_hash UK
        datetime expires_at
        boolean is_active
    }

    TASKS {
        int id PK
        int project_id FK
        int parent_task_id FK
        int created_by_id FK
        int assignee_id FK
        string title
        string priority
        string board_status
        string assignment_status
        date due_date
        boolean is_blocked
        boolean has_internal_extension
        boolean points_awarded
    }

    TASK_BLOCKERS {
        int id PK
        int task_id FK
        int raised_by_id FK
        int resolved_by_id FK
        string blocker_type
        string status
        text reason
        text resolution_note
    }

    DEADLINE_EXTENSIONS {
        int id PK
        int task_id FK
        int requested_by_id FK
        int approved_by_id FK
        date old_due_date
        date new_due_date
        string extension_type
        text reason
    }

    TASK_COMMENTS {
        int id PK
        int task_id FK
        int author_id FK
        text body
    }

    POINT_LEDGERS {
        int id PK
        int organization_id FK
        int user_id FK
        int task_id FK,UK
        int base_points
        int bonus_points
        int total_points
        string period_key
    }

    AUDIT_LOGS {
        int id PK
        int organization_id FK
        int actor_id FK
        int project_id FK
        string target_type
        int target_id
        string action
        text reason
        json diff_payload
    }
```

&nbsp;

### Core Models & Constraints

1. **`organizations` & `organization_settings`**

   * `Organization`: `id`, `name`, `slug` (unique, indexed), `is_active` (boolean; disabling immediately evicts all tenant users).  
   * `OrganizationSettings`: 1-to-1 with `Organization` (auto-provisioned on org creation). Stores `brand_name`, `logo_url`, `theme_preset`, `pending_sla_hours` (`CheckConstraint: pending_sla_hours >= 1`), `allow_client_share_links`, `recognition_enabled`, `recognition_cadence`, and `daily_digest_mode`.  
2. **`users`**

   * Scoped to `organization_id`. Stores `email` (unique), `password_hash`, `full_name`, `role` (`super_admin`, `project_lead`, `member`), `specialty_tag`, `is_active`, `current_tier` (`slate`, `emerald`, `indigo`, `gold`), `ics_token_hash` (SHA-256), and `last_digest_seen_date`.  
3. **`invite_codes`**

   * Stores SHA-256 `code_hash` (raw token is never persisted), `assigned_role` (`CheckConstraint: assigned_role IN ('project_lead', 'member')` — prevents privilege escalation to `super_admin`), `max_uses`, `use_count`, and `expires_at`.  
4. **`projects`, `project_templates` & `project_share_links`**

   * `Project`: `organization_id`, `lead_id` (`ondelete="RESTRICT"` so active leads cannot be deleted without handover), `title`, `status` (`active`, `archived`), `est_completion_date` (master deadline cap).  
   * `ProjectShareLink`: Stores SHA-256 `token_hash`, `expires_at`, and `is_active` for zero-login client portals.  
5. **`tasks`, `task_blockers`, `deadline_extensions` & `task_comments`**

   * `Task`: Self-referential `parent_task_id` capped at **2 tiers** (top-level deliverable → subtask). Tracks `board_status` (`todo`, `in_progress`, `review`, `done`), `assignment_status` (`unassigned`, `pending`, `confirmed`, `declined`), `due_date`, `is_blocked`, `has_internal_extension`, and `points_awarded`.  
   * `TaskBlocker`: Categorized hurdles (`client_blocked`, `technical`, `help_request`, `delay_escalation`) with `status` (`open`, `resolved`), `raised_by_id`, `resolved_by_id`, `resolution_note`, and computed turnaround duration.  
   * `DeadlineExtension`: Audit record of `old_due_date` → `new_due_date`, `extension_type` (`client_blocked` vs. `internal`), and `reason`.  
6. **`point_ledgers` & `audit_logs`**

   * `PointLedger`: Idempotent scoring table (`UniqueConstraint("task_id")` prevents double-awarding points if a task is reopened and re-completed).  
   * `AuditLog`: Append-only JSON diff log (`before` / `after` states, actor, target type/ID, and reason).

### Schema Migration Commands

```sh
# Generate a new Alembic migration after modifying models
flask db migrate -m "describe schema change"

# Apply pending migrations to the configured database
flask db upgrade

# Quick local initialization without migration history (dev/test only)
flask init-db
```

---

## 5\. Authentication, Security & RBAC

### Session Management & Eviction

* **Authentication:** Handled by `Flask-Login` with `session_protection = "strong"` (binds session hash to client IP \+ User-Agent). Passwords are hashed via `werkzeug.security.generate_password_hash` (PBKDF2/scrypt).  
* **Immediate Mid-Session Eviction:** A `@app.before_request` hook checks `current_user.is_active` and `current_user.organization.is_active` on every authenticated request. If a user is deactivated or a tenant is suspended, `logout_user()` is invoked immediately and the session is cleared.  
* **Open-Redirect Protection:** Login `next` parameters are validated against `urlparse` (`netloc == ""` and relative path check) before redirecting.

### Token Hashing (Zero Raw-Token Persistence)

All bearer-style tokens—**Team Invite Codes**, **Client Portal Share Links**, and **Personal `.ics` Calendar Feeds**—are generated via `secrets.token_urlsafe(32)`, displayed **once** upon creation/rotation, and stored strictly as **SHA-256 digests** (`hashlib.sha256`). Even a database read compromise cannot expose active portal or calendar URLs.

### CSRF & HTTP Security Headers

* **CSRF Protection:** `Flask-WTF` (`CSRFProtect`) enforces valid CSRF tokens on all state-changing `POST`/`PUT`/`DELETE` forms and AJAX requests (`X-CSRFToken` header).  
* **Security Headers:** An `@app.after_request` hook injects:  
  * `X-Content-Type-Options: nosniff`  
  * `X-Frame-Options: SAMEORIGIN`  
  * `Referrer-Policy: strict-origin-when-cross-origin`  
  * `X-Robots-Tag: noindex, nofollow` on `/portal/<token>` responses to prevent search engine indexing of client links.

### Role-Based Access Control (RBAC)

* **Route-Level Enforcement:** `@role_required("super_admin", "project_lead")` in `app/utils/decorators.py` verifies active authentication, active organization status, and role membership before executing view logic.  
* **Object-Level & Cross-Tenant Isolation:** Every service function takes `actor: User` or `organization_id: int` explicitly and verifies `resource.organization_id == actor.organization_id` (returning `404` on cross-tenant lookups to prevent IDOR enumeration).

---

## 6\. API / Route Reference

### Authentication & Overview (`/`)

| Method | Path | Auth / Role | Payload / Params | Response / Behavior |
| :---- | :---- | :---- | :---- | :---- |
| `GET` | `/health` | Public | None | `200 OK` JSON `{"status": "ok"}` (verifies DB connectivity). |
| `GET`, `POST` | `/login` | Public | `email`, `password`, `remember_me`, `?next=` | Authenticates user; redirects to validated `next` or `/dashboard`. |
| `GET`, `POST` | `/signup` | Public | `signup_mode`, `invite_code`, `org_name`, `full_name`, `email`, `password` | Creates member/lead via invite (`private`/`saas`) or new org \+ `super_admin` (`saas`). |
| `POST` | `/logout` | Authenticated | `csrf_token` | Clears Flask-Login session and redirects to `/login`. |
| `GET` | `/dashboard` | Authenticated | None | Renders Workspace Overview KPIs, Daily Pulse banner, and recognition standings. |
| `POST` | `/dashboard/digest/ack` | Authenticated | `csrf_token` | Marks `last_digest_seen_date = today` for the current user. |

### Projects & Client Portal Controls (`/projects`, `/portal`)

| Method | Path | Auth / Role | Payload / Params | Response / Behavior |
| :---- | :---- | :---- | :---- | :---- |
| `GET`, `POST` | `/projects/` | Authenticated (`POST`: Lead/Admin) | `title`, `est_completion_date`, `lead_id`, `template_id`, `description` | Lists active/archived projects or creates a new project. |
| `GET` | `/projects/<id>` | Tenant Member | `?filter=all|mine|unassigned|declined` | Renders the 4-column Kanban board (`board.html`). |
| `POST` | `/projects/<id>/archive` | Lead / Admin | `csrf_token`, `reason` | Archives project into read-only mode. |
| `POST` | `/projects/<id>/unarchive` | Lead / Admin | `csrf_token`, `reason` | Reopens archived project (enforces 1-time reopen governance rule). |
| `POST` | `/projects/<id>/share-link` | Lead / Admin | `csrf_token`, `expires_in_days` | Generates or rotates `ProjectShareLink`; flashes raw URL once. |
| `POST` | `/projects/<id>/share-link/revoke` | Lead / Admin | `csrf_token` | Deactivates active share link (`404` on subsequent portal requests). |
| `GET` | `/portal/<raw_token>` | Public (Tokenized) | `raw_token` path param | Renders read-only, redacted Client Progress Portal (`noindex, nofollow`). |

### Kanban Board & Task Governance (`/projects/<id>/tasks`, `/tasks`)

| Method | Path | Auth / Role | Payload / Params | Response / Behavior |
| :---- | :---- | :---- | :---- | :---- |
| `POST` | `/projects/<id>/tasks` | Lead / Admin (Subtasks: Assignee) | `title`, `due_date`, `priority`, `assignee_id`, `parent_task_id` | Creates top-level task or subtask (enforces date cap & 1-day subtask buffer). |
| `POST` | `/tasks/<id>/move` | Owner / Lead / Admin | JSON or Form: `board_status`, `expected_status` | Moves card; returns JSON `{"ok": true}` or `409 Conflict` on stale `expected_status`. |
| `POST` | `/tasks/<id>/respond` | Pending Assignee | `decision` (`confirm`\|`decline`), `decline_reason` | Completes strict acceptance handshake. |
| `POST` | `/tasks/<id>/reassign` | Lead / Admin | `assignee_id`, `resolve_blocker` | Reassigns task/subtask and resets handshake to `pending`. |
| `POST` | `/tasks/<id>/blockers` | Owner / Lead / Admin | `blocker_type`, `reason` | Logs blocker/escalation and flags card `is_blocked = True`. |
| `POST` | `/blockers/<id>/resolve` | Raiser / Lead / Admin | `resolution_note` | Resolves blocker, computes turnaround duration, clears flag if no open blockers remain. |
| `POST` | `/tasks/<id>/extend` | Lead / Admin | `new_due_date`, `extension_type`, `reason` | Extends due date (`<= project.est_completion_date`) and logs `DeadlineExtension`. |

### Calendar, Analytics & Admin Governance (`/calendar`, `/analytics`, `/admin`)

| Method | Path | Auth / Role | Payload / Params | Response / Behavior |
| :---- | :---- | :---- | :---- | :---- |
| `GET` | `/calendar/` | Authenticated | `?year=YYYY&month=MM` | Renders monthly deadline grid and `.ics` feed controls. |
| `POST` | `/calendar/feed/rotate` | Authenticated | `csrf_token` | Generates/rotates SHA-256 `ics_token_hash` and displays personal `.ics` URL once. |
| `GET` | `/calendar/feed/<raw_token>.ics` | Public (Tokenized) | `raw_token` path param | Streams `text/calendar` RFC 5545 VCALENDAR feed for active user tasks. |
| `GET` | `/analytics/` | Lead / Super Admin | None | Renders on-time delivery rate, project health, blocker turnaround, and team workload. |
| `GET`, `POST` | `/admin/settings` | Super Admin | `brand_name`, `theme_preset`, `pending_sla_hours`, `logo`, feature toggles | Updates white-label branding (validates logo MIME/magic bytes) and workspace rules. |
| `GET`, `POST` | `/admin/governance` | Super Admin | Invite creation, user activation/deactivation, lead handover, project purge | Central workspace governance hub. |

---

## 7\. Deployment, CI/CD & Maintenance

### Automated CI/CD Pipeline (GitHub Actions)

Create `.github/workflows/ci.yml` to run the full Pytest suite automatically on every push and pull request across `main`, `uat-sandbox`, and feature branches:

```yaml
name: TaskFlow CI

on:
  push:
    branches: [main, uat-sandbox, "feat/**"]
  pull_request:
    branches: [main, uat-sandbox]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python 3.12
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: "pip"

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Run Pytest security & feature suite
        env:
          FLASK_APP: run.py
          FLASK_ENV: testing
          SECRET_KEY: ci-test-secret-key-not-for-prod
          DATABASE_URL: sqlite:///:memory:
          TENANCY_MODE: private
        run: |
          pytest -v
```

&nbsp;

*(When connected to Render's Auto-Deploy with **Auto-Deploy: After CI Checks Pass** enabled on `uat-sandbox` and `main`, Render will only deploy commits that pass all Pytest checks.)*

### Local Production-Like Smoke Run

Before pushing changes to staging or production, run the app using Gunicorn locally (macOS/Linux/WSL) or in production mode to catch configuration issues:

```sh
export FLASK_ENV=production
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
gunicorn --bind 0.0.0.0:8000 --workers 2 run:app
```

### Hosting & Deployment Models (Render / Cloud PaaS)

TaskFlow supports two commercial deployment topologies without code modifications:

#### 1\. Shared SaaS Deployment (Multi-Tenant Single Instance)

Best for hosting multiple client organizations on one web service and PostgreSQL database:

* **Build Command:** `pip install -r requirements.txt`  
* **Start Command:** `gunicorn run:app`  
* **Environment Variables:**  
  * `FLASK_APP=run.py`  
  * `FLASK_ENV=production`  
  * `DATABASE_URL=<managed-postgresql-internal-url>`  
  * `SECRET_KEY=<generated-32+-char-secret>`  
  * `TENANCY_MODE=saas` *(for self-serve `/signup` org creation)* **or** `TENANCY_MODE=private` *(for concierge CLI onboarding)*  
* **Provisioning a New Client Workspace via CLI:**

```sh
flask create-tenant \
  --name "Client Studio" \
  --admin-email "owner@clientstudio.com" \
  --admin-name "Client Owner" \
  --password "InitialStrongPassword2026!"
```

#### 2\. Dedicated Single-Tenant Deployment (Enterprise)

Best for clients requiring dedicated compute, standalone PostgreSQL backups, and custom subdomains (`tasks.clientdomain.com`):

* Provision a dedicated Web Service \+ PostgreSQL instance from the `main` branch.  
* Set `TENANCY_MODE=private` so external users cannot register outside that client's invite codes.  
* Initialize schema (`flask db upgrade` or `flask init-db`) and run `flask create-tenant` in the service shell.  
* Attach the client's custom domain and `CNAME` DNS record in the host dashboard for automatic TLS/SSL termination.

### CLI Operations & Maintenance Reference

```sh
# Provision a new isolated workspace and Super Admin
flask create-tenant --name "Acme Corp" --admin-email "admin@acme.com" --admin-name "Jane Doe" --password "SecurePassword123!"

# Run daily operational digest across all active tenants (or target one via --org-slug)
flask send-digest
flask send-digest --org-slug atelier-aurelia

# Rebuild local development database with deterministic UAT fixtures
flask seed-dev --reset
```

### Common Debugging Tips

| Symptom | Likely Cause | Resolution |
| :---- | :---- | :---- |
| **`302` redirect to `/login` when testing routes in Pytest** | `Flask-Login` `session_protection = "strong"` invalidates synthetic `session_transaction()` user IDs. | Authenticate tests via `client.post("/login", data={...})` rather than mutating `_user_id` directly. |
| **`404 Not Found` on `/portal/<token>`** | Token was rotated/revoked, expired, or `allow_client_share_links` is `False` in `OrganizationSettings`. | Verify `allow_client_share_links` in **Workspace Settings** and generate a fresh link from the project board toolbar. |
| **`409 Conflict` on Kanban card drag-and-drop** | Another user or tab updated the task's `board_status` after the page loaded (optimistic concurrency guard). | Expected behavior—the board reloads automatically to sync the latest state. |
| **PostgreSQL `OperationalError` on startup** | `DATABASE_URL` uses legacy `postgres://` scheme instead of `postgresql://`. | Ensure `config.py` normalizes `postgres://` → `postgresql://` (already built into `Config`). |
| **`IntegrityError` when deleting a user** | User is currently assigned as `lead_id` on an active or archived `Project` (`ondelete="RESTRICT"`). | Perform an **Emergency Lead Handover** in **Team & Governance** before deactivating or removing the lead. |

&nbsp;