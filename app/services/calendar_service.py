import calendar
import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone
from app.extensions import db
from app.models import Project, Task, User


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def sha256_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def rotate_user_ics_token(user: User) -> str:
    """Generates a new URL-safe ICS feed token and stores only its SHA-256 hash."""
    raw_token = secrets.token_urlsafe(32)
    user.ics_token_hash = sha256_token(raw_token)
    db.session.commit()
    return raw_token


def resolve_user_by_ics_token(raw_token: str) -> User | None:
    """Looks up an active user in an active organization from a raw ICS token."""
    clean = (raw_token or "").strip()
    if len(clean) < 16:
        return None
    token_hash = sha256_token(clean)
    user = User.query.filter_by(ics_token_hash=token_hash, is_active=True).first()
    if user is None or user.organization is None or not user.organization.is_active:
        return None
    return user


def _escape_ics_text(value: str) -> str:
    """Escapes characters per RFC 5545 Section 3.3.11."""
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def build_user_ics_feed(user: User) -> str:
    """Builds a valid RFC 5545 VCALENDAR feed of all open tasks & subtasks assigned to `user`."""
    tasks = (
        Task.query.join(Project, Task.project_id == Project.id)
        .filter(
            Project.organization_id == user.organization_id,
            Project.status == "active",
            Task.assignee_id == user.id,
            Task.board_status != "done",
            Task.assignment_status != "declined",
        )
        .order_by(Task.due_date.asc(), Task.id.asc())
        .all()
    )

    dtstamp = utc_now().strftime("%Y%m%dT%H%M%SZ")
    brand = _escape_ics_text(user.organization.settings.effective_brand_name)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//{brand}//TaskFlow Schedule//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{brand} · My Deadlines",
    ]

    for task in tasks:
        dtstart = task.due_date.strftime("%Y%m%d")
        dtend = (task.due_date + timedelta(days=1)).strftime("%Y%m%d")
        prefix = "[Subtask] " if task.parent_task_id else ""
        blocked_tag = " [BLOCKED]" if task.is_blocked else ""
        summary = _escape_ics_text(f"{prefix}{task.title}{blocked_tag}")

        desc_parts = [
            f"Project: {task.project.title}",
            f"Priority: {task.priority.upper()}",
            f"Status: {task.board_status.replace('_', ' ').title()}",
        ]
        if task.parent_task:
            desc_parts.append(f"Parent Task: {task.parent_task.title}")
        if task.is_blocked and task.blocker_reason:
            desc_parts.append(f"Blocker: {task.blocker_reason}")
        if task.description:
            desc_parts.append(f"Notes: {task.description}")

        description = _escape_ics_text("\n".join(desc_parts))
        uid = f"task-{task.id}@taskflow.org-{user.organization_id}"

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART;VALUE=DATE:{dtstart}",
                f"DTEND;VALUE=DATE:{dtend}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{description}",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def get_workspace_schedule(
    *,
    user: User,
    year: int | None = None,
    month: int | None = None,
) -> dict:
    """
    Returns monthly calendar cells and an upcoming agenda list scoped strictly
    to `user.organization_id`. Members see their assigned deliverables; Leads &
    Super Admins see the full workspace schedule.
    """
    today = date.today()
    target_year = year if (year and 2000 <= year <= 2100) else today.year
    target_month = month if (month and 1 <= month <= 12) else today.month

    first_day = date(target_year, target_month, 1)
    _, days_in_month = calendar.monthrange(target_year, target_month)
    last_day = date(target_year, target_month, days_in_month)

    prev_month_date = first_day - timedelta(days=1)
    next_month_date = last_day + timedelta(days=1)

    query = Task.query.join(Project, Task.project_id == Project.id).filter(
        Project.organization_id == user.organization_id,
        Project.status == "active",
        Task.board_status != "done",
        Task.assignment_status != "declined",
    )
    if user.role == "member":
        query = query.filter(Task.assignee_id == user.id)

    all_open_tasks = query.order_by(Task.due_date.asc(), Task.priority.desc()).all()

    tasks_by_day: dict[date, list[Task]] = {}
    for t in all_open_tasks:
        if first_day <= t.due_date <= last_day:
            tasks_by_day.setdefault(t.due_date, []).append(t)

    cal = calendar.Calendar(firstweekday=6)  # Sunday-first grid
    weeks: list[list[dict]] = []
    for week_dates in cal.monthdatescalendar(target_year, target_month):
        week_cells = []
        for d in week_dates:
            week_cells.append(
                {
                    "date": d,
                    "in_month": d.month == target_month,
                    "is_today": d == today,
                    "tasks": tasks_by_day.get(d, []),
                }
            )
        weeks.append(week_cells)

    overdue_tasks = [t for t in all_open_tasks if t.due_date < today]
    upcoming_tasks = [
        t for t in all_open_tasks if today <= t.due_date <= (today + timedelta(days=14))
    ]

    return {
        "today": today,
        "year": target_year,
        "month": target_month,
        "month_label": first_day.strftime("%B %Y"),
        "prev_year": prev_month_date.year,
        "prev_month": prev_month_date.month,
        "next_year": next_month_date.year,
        "next_month": next_month_date.month,
        "weeks": weeks,
        "overdue_tasks": overdue_tasks,
        "upcoming_tasks": upcoming_tasks,
        "has_ics_token": bool(user.ics_token_hash),
    }