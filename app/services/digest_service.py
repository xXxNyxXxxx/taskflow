from datetime import date, datetime, timedelta, timezone
from app.extensions import db
from app.models import Organization, PointLedger, Project, Task, TaskBlocker, User
from app.services.recognition_service import get_workspace_recognition_summary
from app.services.task_service import is_pending_sla_expired


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def build_workspace_digest(user: User, lookback_hours: int = 24) -> dict:
    """
    Aggregates tenant-isolated operational health, overdue risks, stale pending
    SLAs, open blockers, recent completions, and recognition standings.

    - Members see risks & completions scoped to their assigned tasks.
    - Project Leads & Super Admins see the entire workspace pulse.
    """
    org = user.organization
    settings = org.settings
    mode = settings.daily_digest_mode if settings else "banner"
    today = date.today()
    cutoff_ts = utc_now() - timedelta(hours=lookback_hours)

    base_task_query = Task.query.join(Project, Task.project_id == Project.id).filter(
        Project.organization_id == org.id,
        Project.status == "active",
    )
    if user.role == "member":
        base_task_query = base_task_query.filter(Task.assignee_id == user.id)

    open_tasks = (
        base_task_query.filter(
            Task.board_status != "done",
            Task.assignment_status != "declined",
        )
        .order_by(Task.due_date.asc(), Task.priority.desc())
        .all()
    )

    overdue_tasks = [t for t in open_tasks if t.due_date < today]
    due_soon_tasks = [
        t for t in open_tasks if today <= t.due_date <= (today + timedelta(days=2))
    ]
    sla_hours = settings.pending_sla_hours if settings else 48
    stale_pending_tasks = [
        t for t in open_tasks if is_pending_sla_expired(t, sla_hours)
    ]

    blocker_query = (
        TaskBlocker.query.join(Task, TaskBlocker.task_id == Task.id)
        .join(Project, Task.project_id == Project.id)
        .filter(
            TaskBlocker.organization_id == org.id,
            TaskBlocker.status == "open",
            Project.status == "active",
        )
    )
    if user.role == "member":
        blocker_query = blocker_query.filter(
            (Task.assignee_id == user.id) | (TaskBlocker.raised_by_id == user.id)
        )
    open_blockers = blocker_query.order_by(TaskBlocker.created_at.asc()).all()

    recent_completed = (
        base_task_query.filter(
            Task.board_status == "done",
            Task.completed_at.isnot(None),
            Task.completed_at >= cutoff_ts,
        )
        .order_by(Task.completed_at.desc())
        .limit(8)
        .all()
    )

    active_projects_count = Project.query.filter_by(
        organization_id=org.id, status="active"
    ).count()

    recognition = get_workspace_recognition_summary(org.id, limit=5)

    attention_count = (
        len(overdue_tasks)
        + len(stale_pending_tasks)
        + len(open_blockers)
    )

    return {
        "mode": mode,
        "generated_at": utc_now(),
        "today": today,
        "active_projects_count": active_projects_count,
        "open_tasks_count": len(open_tasks),
        "overdue_tasks": overdue_tasks,
        "due_soon_tasks": due_soon_tasks,
        "stale_pending_tasks": stale_pending_tasks,
        "open_blockers": open_blockers,
        "recent_completed": recent_completed,
        "attention_count": attention_count,
        "recognition": recognition,
    }


def acknowledge_user_digest(user: User) -> None:
    """Stamps User.last_digest_seen_at when a user dismisses/acknowledges the daily banner."""
    user.last_digest_seen_at = utc_now()
    db.session.commit()


def format_plain_text_digest(org: Organization, digest: dict) -> str:
    """Renders a clean plain-text digest summary for CLI/cron email delivery."""
    lines = [
        f"TaskFlow Daily Digest · {org.settings.effective_brand_name} ({digest['today'].isoformat()})",
        f"Active Projects: {digest['active_projects_count']} | Open Tasks: {digest['open_tasks_count']} | Attention Items: {digest['attention_count']}",
        "",
        f"1. Overdue Tasks ({len(digest['overdue_tasks'])}):",
    ]
    for t in digest["overdue_tasks"][:10]:
        who = t.assignee.full_name if t.assignee else "Unassigned"
        lines.append(f"   - [{t.priority.upper()}] {t.title} (Due {t.due_date.isoformat()} · {who})")
    if not digest["overdue_tasks"]:
        lines.append("   - None")

    lines.append(f"\n2. Stale Pending Acceptance ({len(digest['stale_pending_tasks'])}):")
    for t in digest["stale_pending_tasks"][:10]:
        who = t.assignee.full_name if t.assignee else "Unassigned"
        lines.append(f"   - {t.title} (Assigned to {who})")
    if not digest["stale_pending_tasks"]:
        lines.append("   - None")

    lines.append(f"\n3. Open Blockers & Escalations ({len(digest['open_blockers'])}):")
    for b in digest["open_blockers"][:10]:
        lines.append(
            f"   - [{b.blocker_type}] {b.task.title}: {b.reason} (Raised by {b.raised_by.full_name})"
        )
    if not digest["open_blockers"]:
        lines.append("   - None")

    lines.append(f"\n4. Completed in Last 24h ({len(digest['recent_completed'])}):")
    for t in digest["recent_completed"][:10]:
        who = t.assignee.full_name if t.assignee else "Unassigned"
        lines.append(f"   - {t.title} ({who})")
    if not digest["recent_completed"]:
        lines.append("   - None")

    return "\n".join(lines)