# TaskFlow Personal Quick-Start & Cheat Sheet

A multi-tenant, white-label Kanban project management & delivery governance app built with **Python / Flask, SQLAlchemy, PostgreSQL, and Bootstrap**.

## Documentation

* **[User Manual](docs/images/TaskFlow_User_Manual.md)** — End-user, Super Admin, Project Lead, and Client Portal guide
* **[Developer Manual](docs/TaskFlow_Developer_Manual.md)** — System architecture, ER diagram, RBAC, API reference, and deployment guide

## 1. Quick Start (Coming Back After a Break)

```bash
# 1. Activate virtual environment (Windows Git Bash)
source .venv/Scripts/activate

# 2. Run all automated tests (should pass 32/32)
pytest -v

# 3. Start local dev server -> http://127.0.0.1:5000
flask run
```

*(If your local SQLite DB was wiped or you want fresh demo data, run `flask seed-dev --reset`.)*

## 2. Default Local Dev Logins

Password for all seeded accounts: **`TaskFlowDev123!`**

| Workspace | Role | Email | What to Test | 
| :--- | :--- | :--- | :--- | 
| **Aurelia Studio** | `super_admin` | `admin@aurelia.dev` | Workspace Settings, Invite Codes, Analytics, Lead Handover | 
| **Aurelia Studio** | `project_lead` | `lead@aurelia.dev` | Create Projects, Assign Tasks, Client Portal links, Analytics | 
| **Aurelia Studio** | `member` | `joey@aurelia.dev` | Accept/Decline Tasks, Kanban Drag-and-Drop, Subtasks, Blockers | 
| **Aurelia Studio** | `member` | `iris@aurelia.dev` | Pending SLA tasks, Calendar `.ics` feed | 
| **Northstar Logistics** | `super_admin` | `admin@northstar.dev` | Cross-tenant isolation check (cannot see Aurelia data) | 

## 3. Essential CLI Commands

```bash
# Spin up a brand-new client workspace (Tenant + Super Admin)
flask create-tenant \
  --name "Client Studio" \
  --admin-email "owner@clientstudio.com" \
  --admin-name "Client Owner" \
  --password "StrongPassword2026!"

# Reset and re-seed local dev fixtures
flask seed-dev --reset

# Print daily operational digests for active workspaces
flask send-digest
```

## 4. Environment Variables (`.env` / Render)

```env
FLASK_APP=run.py
FLASK_ENV=development          # Use 'production' on Render
SECRET_KEY=change-me-32-chars  # Generate random hex in production
DATABASE_URL=sqlite:///taskflow.db
TENANCY_MODE=private           # 'private' = invite/CLI only | 'saas' = self-serve /signup
```

## 5. Git & Render Branch Workflow

* **`feat/*`** → Active feature development branches.
* **`uat-sandbox`** → Deploys to Render UAT staging environment for live testing.
* **`main`** → Production-ready release branch.

```bash
# Typical release flow
git checkout uat-sandbox && git merge <branch> && git push origin uat-sandbox
git checkout main && git merge <branch> && git push origin main
```

## 6. Where Key Features Live in the Codebase

* **App Factory & Security Hooks:** `app/__init__.py`
* **CLI Commands (`create-tenant`, `seed-dev`):** `app/cli.py`
* **Kanban & Governance Logic:** `app/services/task_service.py` & `app/blueprints/board/`
* **Client Portal (Read-Only + Redaction):** `app/services/share_service.py` & `app/blueprints/portal/`
* **Workspace Analytics:** `app/services/analytics_service.py` & `app/blueprints/analytics/`
* **Recognition Points & Tiers:** `app/services/recognition_service.py`
* **Calendar & `.ics` Feeds:** `app/services/calendar_service.py` & `app/blueprints/calendar/`
* **Documentation & Screenshots:** `docs/USER_MANUAL.md`, `docs/DEVELOPER_MANUAL.md`, `docs/images/`