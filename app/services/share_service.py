import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import selectinload
from app.extensions import db
from app.models import AuditLog, Project, ProjectShareLink, Task, User


class ShareServiceError(Exception):
    """Domain validation error for client portal share link operations."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def sha256_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _assert_can_manage_share_link(project: Project, actor: User) -> None:
    if actor.organization_id != project.organization_id:
        raise ShareServiceError("Project not found in your workspace.")
    if actor.role != "super_admin" and project.lead_id != actor.id:
        raise ShareServiceError(
            "Only the Project Lead or Super Admin can manage client share links."
        )


def get_active_project_share_link(project_id: int, organization_id: int) -> ProjectShareLink | None:
    """Returns the current active, unexpired share link for a tenant project, if any."""
    project = Project.query.filter_by(
        id=project_id, organization_id=organization_id
    ).first()
    if project is None:
        return None

    link = (
        ProjectShareLink.query.filter_by(project_id=project.id, is_active=True)
        .order_by(ProjectShareLink.created_at.desc())
        .first()
    )
    if link is None:
        return None

    if link.expires_at is not None and normalize_utc(link.expires_at) <= utc_now():
        return None

    return link


def create_project_share_link(
    *,
    project_id: int,
    actor: User,
    expires_in_days: int | None = 30,
) -> tuple[ProjectShareLink, str]:
    """
    Creates a new SHA-256 hashed client share link for `project_id`, automatically
    deactivating any prior active link for the same project so at most one link
    is live at a time. Returns `(link, raw_token)`.
    """
    project = Project.query.filter_by(
        id=project_id, organization_id=actor.organization_id
    ).first()
    if project is None:
        raise ShareServiceError("Project not found in your workspace.")

    _assert_can_manage_share_link(project, actor)

    settings = project.organization.settings
    if settings and not settings.allow_client_share_links:
        raise ShareServiceError(
            "Client share links are disabled in Workspace Settings."
        )

    expires_at: datetime | None = None
    if expires_in_days is not None:
        if expires_in_days < 1 or expires_in_days > 365:
            raise ShareServiceError("Expiration must be between 1 and 365 days.")
        expires_at = utc_now() + timedelta(days=expires_in_days)

    # Deactivate any existing active links for this project
    existing_links = ProjectShareLink.query.filter_by(
        project_id=project.id, is_active=True
    ).all()
    for old_link in existing_links:
        old_link.is_active = False

    raw_token = secrets.token_urlsafe(32)
    link = ProjectShareLink(
        project_id=project.id,
        token_hash=sha256_token(raw_token),
        created_by_id=actor.id,
        expires_at=expires_at,
        is_active=True,
    )
    db.session.add(link)
    db.session.flush()

    db.session.add(
        AuditLog(
            organization_id=actor.organization_id,
            actor_id=actor.id,
            project_id=project.id,
            target_type="project_share_link",
            target_id=link.id,
            action="client_share_link_created",
            reason=(
                f"Generated client preview link (expires in {expires_in_days} days)."
                if expires_in_days
                else "Generated non-expiring client preview link."
            ),
        )
    )
    db.session.commit()
    return link, raw_token


def revoke_project_share_link(
    *,
    project_id: int,
    actor: User,
) -> int:
    """Revokes all active client share links on `project_id`. Returns count revoked."""
    project = Project.query.filter_by(
        id=project_id, organization_id=actor.organization_id
    ).first()
    if project is None:
        raise ShareServiceError("Project not found in your workspace.")

    _assert_can_manage_share_link(project, actor)

    active_links = ProjectShareLink.query.filter_by(
        project_id=project.id, is_active=True
    ).all()
    if not active_links:
        raise ShareServiceError("No active client share link found for this project.")

    for link in active_links:
        link.is_active = False

    db.session.add(
        AuditLog(
            organization_id=actor.organization_id,
            actor_id=actor.id,
            project_id=project.id,
            target_type="project_share_link",
            target_id=active_links[0].id,
            action="client_share_link_revoked",
            reason=f"Revoked {len(active_links)} active client share link(s).",
        )
    )
    db.session.commit()
    return len(active_links)


def resolve_client_portal_payload(raw_token: str) -> dict | None:
    """
    Validates a raw public share token and returns a strictly redacted,
    read-only dictionary payload safe for unauthenticated client rendering.
    Returns None on invalid, expired, revoked, or workspace-disabled links.
    """
    clean_token = (raw_token or "").strip()
    if len(clean_token) < 16:
        return None

    token_hash = sha256_token(clean_token)
    link = ProjectShareLink.query.filter_by(
        token_hash=token_hash, is_active=True
    ).first()
    if link is None:
        return None

    if link.expires_at is not None and normalize_utc(link.expires_at) <= utc_now():
        return None

    project = (
        Project.query.options(
            selectinload(Project.tasks).selectinload(Task.subtasks),
            selectinload(Project.tasks).selectinload(Task.blockers),
        )
        .filter_by(id=link.project_id)
        .first()
    )
    if project is None:
        return None

    org = project.organization
    if org is None or not org.is_active:
        return None

    settings = org.settings
    if settings and not settings.allow_client_share_links:
        return None

    column_labels = (settings.column_labels if settings else None) or {
        "todo": "To Do",
        "in_progress": "In Progress",
        "review": "In Review",
        "done": "Done",
    }

    top_level_tasks = sorted(
        [t for t in project.tasks if t.parent_task_id is None],
        key=lambda t: (t.due_date, t.id),
    )

    total_deliverables = len(top_level_tasks)
    completed_deliverables = sum(1 for t in top_level_tasks if t.board_status == "done")
    progress_pct = (
        round((completed_deliverables / total_deliverables) * 100)
        if total_deliverables > 0
        else 0
    )

    status_counts = {
        "todo": sum(1 for t in top_level_tasks if t.board_status == "todo"),
        "in_progress": sum(1 for t in top_level_tasks if t.board_status == "in_progress"),
        "review": sum(1 for t in top_level_tasks if t.board_status == "review"),
        "done": completed_deliverables,
    }

    client_action_items: list[dict] = []
    safe_deliverables: list[dict] = []

    for task in top_level_tasks:
        # Expose ONLY open 'client_blocked' hurdles; strictly redact internal blockers
        client_blockers = [
            b.reason
            for b in task.blockers
            if b.status == "open" and b.blocker_type == "client_blocked"
        ]
        for reason in client_blockers:
            client_action_items.append(
                {
                    "deliverable_title": task.title,
                    "due_date": task.due_date,
                    "reason": reason,
                }
            )

        subtasks = list(task.subtasks)
        subtasks_done = sum(1 for s in subtasks if s.board_status == "done")

        safe_deliverables.append(
            {
                "title": task.title,
                "priority": task.priority,
                "board_status": task.board_status,
                "status_label": column_labels.get(task.board_status, task.board_status),
                "due_date": task.due_date,
                "subtasks_total": len(subtasks),
                "subtasks_done": subtasks_done,
                "client_blockers": client_blockers,
            }
        )

    return {
        "brand_name": settings.effective_brand_name if settings else org.name,
        "logo_url": settings.logo_url if settings else None,
        "theme_preset": settings.theme_preset if settings else "calm_sage",
        "accent_hex": (settings.custom_accent_hex if settings else None) or "#4A6B5D",
        "project_title": project.title,
        "project_description": project.description,
        "project_status": project.status,
        "est_completion_date": project.est_completion_date,
        "lead_name": project.lead.full_name if project.lead else "Project Lead",
        "expires_at": link.expires_at,
        "total_deliverables": total_deliverables,
        "completed_deliverables": completed_deliverables,
        "progress_pct": progress_pct,
        "column_labels": column_labels,
        "status_counts": status_counts,
        "client_action_items": client_action_items,
        "deliverables": safe_deliverables,
    }