# TaskFlow Local & Self-Hosted Setup Manual

**On-Premise & Office LAN Installation Guide for Clients and IT Administrators**

This manual walks you through installing, configuring, and running **TaskFlow** locally on a Windows PC, macOS workstation, Linux server, or Docker host—with **zero cloud dependency**. Your team data stays 100% on your own hardware while teammates connect over your local office network (LAN) or secure VPN.

---

## Table of Contents

1. [System Requirements & Choosing Your Setup](#1-system-requirements--choosing-your-setup)
2. [Option A: Direct Python Setup (Windows, macOS & Linux)](#2-option-a-direct-python-setup-windows-macos--linux)
3. [Option B: Docker Compose Setup (Recommended for IT / Servers)](#3-option-b-docker-compose-setup-recommended-for-it--servers)
4. [Connecting Your Team Over Office Wi-Fi / LAN](#4-connecting-your-team-over-office-wi-fi--lan)
5. [Running TaskFlow Automatically on Startup](#5-running-taskflow-automatically-on-startup)
6. [Data Backups & Restores](#6-data-backups--restores)
7. [Troubleshooting Local Hosting](#7-troubleshooting-local-hosting)

---

## 1. System Requirements & Choosing Your Setup

### Hardware & Software Prerequisites

* **Operating System:** Windows 10/11, Windows Server 2019+, macOS 12+, or Ubuntu/Debian Linux 22.04+
* **Hardware:** Minimum 2 CPU cores, 2 GB RAM, and 5 GB free disk space
* **Network:** Static local IP address recommended for the host computer (e.g., `192.168.1.50`) so team bookmarks never change

### Choosing Your Database & Installation Method

| Team Size & Environment | Recommended Database | Recommended Setup Method |
| :--- | :--- | :--- |
| **1 – 15 Users (Small Office / Studio)** | **SQLite** *(built-in, zero setup)* | **Option A: Direct Python Setup** |
| **15+ Users (High Concurrency / Enterprise)** | **PostgreSQL 15+** | **Option B: Docker Compose** *(or Option A + PostgreSQL)* |

---

## 2. Option A: Direct Python Setup (Windows, macOS & Linux)

### Step 1: Install Python 3.12+

1. Download **Python 3.12** (or newer) from [python.org](https://www.python.org/downloads/).
2. **Windows Users:** On the first installer screen, **check the box labeled `Add python.exe to PATH`** before clicking **Install Now**.
3. Open your terminal (**PowerShell** on Windows, **Terminal** on macOS/Linux) and verify Python is installed:
   ```bash
   python --version
   ```

### Step 2: Extract TaskFlow & Create a Virtual Environment

1. Extract the TaskFlow release folder to a permanent location on your host machine (e.g., `C:\TaskFlow` on Windows or `/opt/taskflow` on Linux/macOS).
2. Open a terminal inside that folder and create an isolated Python virtual environment:

   **Windows (PowerShell):**
   ```powershell
   cd C:\TaskFlow
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   *(If PowerShell displays an execution policy message, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.)*

   **macOS / Linux:**
   ```bash
   cd /opt/taskflow
   python3 -m venv .venv
   source .venv/bin/activate
   ```

### Step 3: Install Application Dependencies

With `(.venv)` active in your terminal prompt, install the required packages:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

*(Windows hosts: also install `waitress` as your production Windows web server: `pip install waitress`.)*

### Step 4: Configure Your Local `.env` File

Create a file named `.env` inside the root `TaskFlow` folder and paste the configuration below:

```env
FLASK_APP=run.py
FLASK_ENV=production
TENANCY_MODE=private

# Replace this with a long random string (32+ characters)
SECRET_KEY=replace-with-a-long-random-secret-key-at-least-32-chars

# Set to False when accessing via http://192.168.x.x on a local office LAN without SSL
SESSION_COOKIE_SECURE=False

# Database Option 1: Built-in SQLite (Zero extra setup)
DATABASE_URL=sqlite:///taskflow_local.db

# Database Option 2: Local PostgreSQL (Uncomment if using PostgreSQL)
# DATABASE_URL=postgresql://taskflow_user:StrongPassword@localhost:5432/taskflow
```

> **Security Tip:** Generate a strong `SECRET_KEY` instantly by running:
> ```bash
> python -c "import secrets; print(secrets.token_hex(32))"
> ```

### Step 5: Initialize the Database & Create Your Company Workspace

Run the following two commands once to build your database tables and provision your company's Super Admin account:

```bash
# 1. Create database tables
flask init-db

# 2. Provision your company workspace and Super Admin
flask create-tenant \
  --name "Your Company Name" \
  --admin-email "admin@yourcompany.com" \
  --admin-name "Workspace Admin" \
  --password "ChangeThisPassword2026!"
```

### Step 6: Start the Production Local Server

Do **not** use `flask run` for daily office operations—start a production WSGI server bound to `0.0.0.0` so every workstation on your local network can connect:

* **Windows (Waitress):**
  ```powershell
  waitress-serve --host=0.0.0.0 --port=8000 run:app
  ```
* **macOS / Linux (Gunicorn):**
  ```bash
  gunicorn --workers 3 --bind 0.0.0.0:8000 run:app
  ```

Open `http://127.0.0.1:8000/login` on the host computer to verify the sign-in page loads cleanly.

---

## 3. Option B: Docker Compose Setup (Recommended for IT / Servers)

If your server runs **Docker Desktop** or **Docker Engine**, you can run TaskFlow alongside a dedicated **PostgreSQL 16** database in isolated containers without installing Python on the host OS.

### Step 1: Create `Dockerfile` and `docker-compose.yml`

Place these two files in the root `TaskFlow` folder:

**`Dockerfile`:**
```dockerfile
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["gunicorn", "--workers", "3", "--bind", "0.0.0.0:8000", "run:app"]
```

**`docker-compose.yml`:**
```yaml
services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: taskflow
      POSTGRES_USER: taskflow_user
      POSTGRES_PASSWORD: ChangeThisDbPassword2026!
    volumes:
      - taskflow_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U taskflow_user -d taskflow"]
      interval: 5s
      timeout: 5s
      retries: 5

  web:
    build: .
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "8000:8000"
    environment:
      FLASK_APP: run.py
      FLASK_ENV: production
      TENANCY_MODE: private
      SECRET_KEY: replace-with-a-32-character-random-secret-key
      SESSION_COOKIE_SECURE: "False"
      DATABASE_URL: postgresql://taskflow_user:ChangeThisDbPassword2026!@db:5432/taskflow

volumes:
  taskflow_pgdata:
```

### Step 2: Launch Containers & Provision Your Workspace

```bash
# 1. Build and start PostgreSQL + TaskFlow in the background
docker compose up -d --build

# 2. Initialize database tables inside the web container
docker compose exec web flask init-db

# 3. Create your company workspace and Super Admin
docker compose exec web flask create-tenant \
  --name "Your Company Name" \
  --admin-email "admin@yourcompany.com" \
  --admin-name "Workspace Admin" \
  --password "ChangeThisPassword2026!"
```

---

## 4. Connecting Your Team Over Office Wi-Fi / LAN

Once TaskFlow is running on port `8000`, teammates on the same office network can connect immediately without installing anything on their computers:

1. **Find the Host Machine's Local IP Address:**
   * **Windows:** Open Command Prompt/PowerShell and run `ipconfig` → look for **IPv4 Address** (e.g., `192.168.1.50`).
   * **macOS / Linux:** Run `hostname -I` or `ifconfig` → look for your local `192.168.x.x` or `10.x.x.x` address.
2. **Allow Port `8000` Through the Host Firewall:**
   * **Windows Defender Firewall:** Open *Windows Defender Firewall with Advanced Security* → *Inbound Rules* → *New Rule* → *Port* → **TCP `8000`** → *Allow the connection* (apply to Private/Domain networks).
   * **Ubuntu/Debian (`ufw`):** Run `sudo ufw allow 8000/tcp`.
3. **Share the URL with Your Team:**
   * Teammates open **`http://192.168.1.50:8000/login`** in Chrome, Edge, Safari, or Firefox.
   * Your Super Admin generates invite codes in **Team & Governance**, and teammates register at **`http://192.168.1.50:8000/signup`**.

> **Optional External Client Portal Access:** If you want external clients outside your office to view read-only **Client Portal** links (`/portal/<token>`), expose port `8000` securely using **Cloudflare Tunnel** (`cloudflared`) or an **Nginx/Caddy** reverse proxy with HTTPS—never expose raw port `8000` directly to the public internet without TLS.

---

## 5. Running TaskFlow Automatically on Startup

### Windows (Task Scheduler)
1. Create a file named `start_taskflow.bat` inside `C:\TaskFlow`:
   ```bat
   @echo off
   cd /d C:\TaskFlow
   call .venv\Scripts\activate.bat
   waitress-serve --host=0.0.0.0 --port=8000 run:app
   ```
2. Open **Task Scheduler** → **Create Basic Task** → Name it `TaskFlow Server`.
3. Set Trigger to **When the computer starts**, Action to **Start a program**, and browse to `C:\TaskFlow\start_taskflow.bat`.
4. Open the task's **Properties** and check **Run whether user is logged on or not**.

### Linux (`systemd` Service)
Create `/etc/systemd/system/taskflow.service`:

```ini
[Unit]
Description=TaskFlow Local Workspace Server
After=network.target

[Service]
User=www-data
WorkingDirectory=/opt/taskflow
EnvironmentFile=/opt/taskflow/.env
ExecStart=/opt/taskflow/.venv/bin/gunicorn --workers 3 --bind 0.0.0.0:8000 run:app
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start the background service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now taskflow
```

---

## 6. Data Backups & Restores

Because all project data, audit trails, and uploaded logos live locally on your server, schedule automated daily backups to a separate drive or NAS.

### Backing Up SQLite
1. Locate your database file (`instance/taskflow_local.db` or `taskflow_local.db` in your project root) and your `app/static/uploads/` folder (if custom logos were uploaded).
2. Copy both to your backup folder daily (for maximum safety, stop the TaskFlow service briefly or use SQLite's online backup command):
   ```bash
   python -c "import sqlite3; src=sqlite3.connect('instance/taskflow_local.db'); dst=sqlite3.connect('backup_taskflow.db'); src.backup(dst); dst.close(); src.close()"
   ```

### Backing Up PostgreSQL (Docker or Native)
* **Docker Compose:**
  ```bash
  docker compose exec -T db pg_dump -U taskflow_user taskflow > taskflow_backup_$(date +%F).sql
  ```
* **Native PostgreSQL:**
  ```bash
  pg_dump -U taskflow_user taskflow > taskflow_backup_$(date +%F).sql
  ```

---

## 7. Troubleshooting Local Hosting

| Issue | Cause | Solution |
| :--- | :--- | :--- |
| **Sign-in page reloads without logging in (no error shown)** | `SESSION_COOKIE_SECURE` is `True`, which blocks cookies over plain `http://` LAN addresses. | Set `SESSION_COOKIE_SECURE=False` in `.env` (or `docker-compose.yml`) and restart the server. |
| **Other office PCs get "This site can't be reached"** | Server is bound to `127.0.0.1` instead of `0.0.0.0`, or Windows/Linux firewall is blocking port `8000`. | Verify `--bind 0.0.0.0:8000` (or `--host=0.0.0.0`) and allow TCP port `8000` in your host firewall. |
| **`flask create-tenant` says "An organization with slug already exists"** | A workspace with that name/slug was already initialized. | Sign in with your existing Super Admin account, or pass a distinct `--slug` flag. |
| **Want to reset a forgotten local Super Admin password** | No external email server is configured for password resets on an offline LAN. | Run a one-line Python reset in the project terminal:<br>`python -c "from app import create_app; from app.extensions import db; from app.models import User; from werkzeug.security import generate_password_hash; app=create_app(); app.app_context().push(); u=User.query.filter_by(email='admin@yourcompany.com').first(); u.password_hash=generate_password_hash('NewPassword2026!'); db.session.commit()"` |