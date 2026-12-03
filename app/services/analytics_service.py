from datetime import date, datetime, timezone
from sqlalchemy.orm import selectinload
from app.models import (
    DeadlineExtension,
    Project,
    Task,
    TaskBlocker,
    User,
)
from app.services.recognition_service import get_workspace_recognition_summary


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_workspace_analytics(organization_id: int) -> dict:
    """
    Aggregates tenant-isolated delivery health, blocker bottlenecks, project
    progress, teammate workload balance, and recognition metrics.

    - Project & overall completion rates count top-level deliverables (`parent_task_id is None`)
      so micro-subtasks never skew milestone percentages.
    - Teammate workload counts both top-level tasks and subtasks so no active work is hidden.
    - Ratios return `None` when denominator == 0 so templates distinguish 'No data yet' from '0%'.
    """
    today = date.today()

    projects = (
        Project.query.options(
            selectinload(Project.tasks),
            selectinload(Project.lead),
        )
        .filter_by(organization_id=organization_id)
        .order_by(Project.status.asc(), Project.est_completion_date.asc())
        .all()
    )

    all_tasks: list[Task] = []
    for p in projects:
        all_tasks.extend(p.tasks)

    top_level_tasks = [t for t in all_tasks if t.parent_task_id is None]
    completed_top_level = [
        t for t in top_level_tasks if t.board_status == "done" and t.completed_at is not None
    ]

    on_time_count = sum(
        1
        for t in completed_top_level
        if normalize_utc(t.completed_at).date() <= t.due_date
    )
    on_time_rate_pct = (
        round((on_time_count / len(completed_top_level)) * 100)
        if completed_top_level
        else None
    )

    # Deadline extension split (client_blocked vs internal)
    extensions = (
        DeadlineExtension.query.join(Task, DeadlineExtension.task_id == Task.id)
        .join(Project, Task.project_id == Project.id)
        .filter(Project.organization_id == organization_id)
        .all()
    )
    client_ext_count = sum(1 for e in extensions if e.extension_type == "client_blocked")
    internal_ext_count = sum(1 for e in extensions if e.extension_type == "internal")

    # Blocker bottleneck breakdown & average resolution hours
    blockers = (
        TaskBlocker.query.filter_by(organization_id=organization_id)
        .order_by(TaskBlocker.created_at.desc())
        .all()
    )
    blocker_types = ("client_blocked", "technical", "help_request", "delay_escalation")
    blocker_breakdown: list[dict] = []
    for b_type in blocker_types:
        matching = [b for b in blockers if b.blocker_type == b_type]
        open_cnt = sum(1 for b in matching if b.status == "open")
        resolved = [
            b for b in matching if b.status == "resolved" and b.resolved_at is not None
        ]
        avg_hours: float | None = None
        if resolved:
            total_hrs = sum(
                max(
                    0.0,
                    (normalize_utc(b.resolved_at) - normalize_utc(b.created_at)).total_seconds()
                    / 3600.0,
                )
                for b in resolved
            )
            avg_hours = round(total_hrs / len(resolved), 1)

        blocker_breakdown.append(
            {
                "blocker_type": b_type,
                "label": b_type.replace("_", " ").title(),
                "total": len(matching),
                "open_count": open_cnt,
                "resolved_count": len(resolved),
                "avg_resolution_hours": avg_hours,
            }
        )

    # Per-project delivery health rows
    project_rows: list[dict] = []
    for p in projects:
        p_top = [t for t in p.tasks if t.parent_task_id is None]
        p_done = sum(1 for t in p_top if t.board_status == "done")
        p_blocked = sum(1 for t in p.tasks if t.is_blocked and t.board_status != "done")
        p_overdue = sum(
            1
            for t in p.tasks
            if t.board_status != "done"
            and t.assignment_status != "declined"
            and t.due_date < today
        )
        completion_pct = round((p_done / len(p_top)) * 100) if p_top else 0

        project_rows.append(
            {
                "id": p.id,
                "title": p.title,
                "status": p.status,
                "lead_name": p.lead.full_name if p.lead else "Unassigned",
                "est_completion_date": p.est_completion_date,
                "total_deliverables": len(p_top),
                "completed_deliverables": p_done,
                "completion_pct": completion_pct,
                "blocked_count": p_blocked,
                "overdue_count": p_overdue,
            }
        )

    # Teammate active workload distribution (includes both parent tasks and subtasks)
    active_members = (
        User.query.filter_by(organization_id=organization_id, is_active=True)
        .order_by(User.full_name.asc())
        .all()
    )
    workload_rows: list[dict] = []
    for member in active_members:
        assigned = [
            t
            for t in all_tasks
            if t.assignee_id == member.id and t.assignment_status != "declined"
        ]
        open_assigned = [t for t in assigned if t.board_status != "done"]
        done_assigned = [t for t in assigned if t.board_status == "done"]
        blocked_assigned = [t for t in open_assigned if t.is_blocked]
        overdue_assigned = [t for t in open_assigned if t.due_date < today]

        workload_rows.append(
            {
                "user_id": member.id,
                "full_name": member.full_name,
                "role": member.role,
                "specialty_tag": member.specialty_tag,
                "current_tier": member.current_tier,
                "open_count": len(open_assigned),
                "blocked_count": len(blocked_assigned),
                "overdue_count": len(overdue_assigned),
                "done_count": len(done_assigned),
            }
        )

    workload_rows.sort(key=lambda r: (-r["open_count"], r["full_name"]))
    recognition = get_workspace_recognition_summary(organization_id, limit=10)

    return {
        "today": today,
        "total_projects": len(projects),
        "active_projects": sum(1 for p in projects if p.status == "active"),
        "total_deliverables": len(top_level_tasks),
        "completed_deliverables": len(completed_top_level),
        "on_time_count": on_time_count,
        "on_time_rate_pct": on_time_rate_pct,
        "total_extensions": len(extensions),
        "client_ext_count": client_ext_count,
        "internal_ext_count": internal_ext_count,
        "total_blockers": len(blockers),
        "open_blockers_count": sum(1 for b in blockers if b.status == "open"),
        "blocker_breakdown": blocker_breakdown,
        "project_rows": project_rows,
        "workload_rows": workload_rows,
        "recognition": recognition,
    }