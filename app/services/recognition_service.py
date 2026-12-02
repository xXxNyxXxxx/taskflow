from datetime import date, datetime, timezone
from sqlalchemy import func
from app.extensions import db
from app.models import OrganizationSettings, PointLedger, Task, User

TIER_ORDER = ("slate", "emerald", "indigo", "gold")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def compute_period_key(cadence: str, ref_date: date | None = None) -> str:
    """Builds the PointLedger.period_key matching the workspace's tier_reset_cadence."""
    target = ref_date or date.today()
    if cadence == "monthly":
        return target.strftime("%Y-%m")
    if cadence == "quarterly":
        quarter = ((target.month - 1) // 3) + 1
        return f"{target.year}-Q{quarter}"
    return "lifetime"


def calculate_task_points(
    *,
    task: Task,
    settings: OrganizationSettings,
    completed_at: datetime,
) -> tuple[int, int, int]:
    """
    Computes (base_points, bonus_points, total_points) for a completed task.

    - Subtasks award 40% of their priority weight (minimum 1 pt) so breaking work
      down is rewarded without inflating parent deliverables.
    - Completing on or before task.due_date earns `on_time_bonus_pct` of base_points.
    - Client-blocked extensions and resolved TaskBlockers preserve `has_internal_extension=False`
      and keep 100% of the on-time bonus.
    - Internal deadline extensions (`has_internal_extension=True`) reduce the on-time
      bonus by `internal_ext_penalty_pct` (floored at 0).
    """
    weights = settings.priority_weights or {}
    raw_weight = int(weights.get(task.priority, 25))
    base_points = max(1, round(raw_weight * 0.4)) if task.parent_task_id is not None else max(1, raw_weight)

    completed_day = completed_at.date()
    is_on_time = completed_day <= task.due_date

    if not is_on_time:
        bonus_points = 0
    else:
        raw_bonus = round(base_points * (settings.on_time_bonus_pct / 100.0))
        if task.has_internal_extension:
            keep_ratio = max(0.0, 1.0 - (settings.internal_ext_penalty_pct / 100.0))
            bonus_points = max(0, round(raw_bonus * keep_ratio))
        else:
            bonus_points = max(0, raw_bonus)

    total_points = base_points + bonus_points
    return base_points, bonus_points, total_points


def recalculate_user_tier(*, user: User, settings: OrganizationSettings) -> str:
    """Recomputes user.current_tier based on the workspace's active cadence window."""
    cadence = settings.tier_reset_cadence or "lifetime"
    query = db.session.query(func.coalesce(func.sum(PointLedger.total_points), 0)).filter(
        PointLedger.organization_id == user.organization_id,
        PointLedger.user_id == user.id,
    )

    if cadence != "lifetime":
        active_key = compute_period_key(cadence)
        query = query.filter(PointLedger.period_key == active_key)

    accumulated = int(query.scalar() or 0)
    thresholds = settings.tier_thresholds or {}

    resolved_tier = "slate"
    for tier_name in TIER_ORDER:
        min_pts = int(thresholds.get(tier_name, 0))
        if accumulated >= min_pts:
            resolved_tier = tier_name

    user.current_tier = resolved_tier
    return resolved_tier


def award_task_points(*, task: Task, commit: bool = False) -> PointLedger | None:
    """
    Idempotently awards points when a confirmed task transitions to 'done'.

    Safe against Super Admin reopens (`done -> review -> done`): once
    `task.points_awarded` is True or a PointLedger row exists for `task.id`,
    this function is a strict no-op.
    """
    if task.board_status != "done":
        return None
    if task.points_awarded:
        return None
    if task.assignment_status != "confirmed":
        return None
    if not task.assignee_id:
        return None

    assignee = db.session.get(User, task.assignee_id)
    if assignee is None or not assignee.is_active:
        return None

    project = task.project
    settings = project.organization.settings
    if not settings or not settings.recognition_enabled:
        return None

    existing = PointLedger.query.filter_by(task_id=task.id).first()
    if existing is not None:
        task.points_awarded = True
        if commit:
            db.session.commit()
        return existing

    completed_ts = task.completed_at or utc_now()
    base_pts, bonus_pts, total_pts = calculate_task_points(
        task=task,
        settings=settings,
        completed_at=completed_ts,
    )
    period_key = compute_period_key(settings.tier_reset_cadence, completed_ts.date())

    entry = PointLedger(
        organization_id=project.organization_id,
        user_id=assignee.id,
        task_id=task.id,
        base_points=base_pts,
        bonus_points=bonus_pts,
        total_points=total_pts,
        period_key=period_key,
    )
    task.points_awarded = True
    db.session.add(entry)
    db.session.flush()

    recalculate_user_tier(user=assignee, settings=settings)

    if commit:
        db.session.commit()
    return entry


def get_workspace_recognition_summary(organization_id: int, limit: int = 10) -> dict:
    """Returns tenant-isolated points totals and recent awards for overview/analytics."""
    settings = OrganizationSettings.query.filter_by(organization_id=organization_id).first()
    enabled = bool(settings.recognition_enabled) if settings else True
    cadence = settings.tier_reset_cadence if settings else "lifetime"

    totals_query = (
        db.session.query(
            User.id,
            User.full_name,
            User.role,
            User.current_tier,
            func.coalesce(func.sum(PointLedger.total_points), 0).label("points"),
            func.count(PointLedger.id).label("completed_count"),
        )
        .outerjoin(
            PointLedger,
            (PointLedger.user_id == User.id)
            & (PointLedger.organization_id == organization_id)
            & (
                True
                if cadence == "lifetime"
                else PointLedger.period_key == compute_period_key(cadence)
            ),
        )
        .filter(User.organization_id == organization_id, User.is_active.is_(True))
        .group_by(User.id, User.full_name, User.role, User.current_tier)
        .order_by(func.coalesce(func.sum(PointLedger.total_points), 0).desc(), User.full_name.asc())
        .limit(limit)
    )

    standings = [
        {
            "user_id": row.id,
            "full_name": row.full_name,
            "role": row.role,
            "current_tier": row.current_tier,
            "points": int(row.points or 0),
            "completed_count": int(row.completed_count or 0),
        }
        for row in totals_query.all()
    ]

    recent_awards = (
        PointLedger.query.filter_by(organization_id=organization_id)
        .order_by(PointLedger.awarded_at.desc())
        .limit(8)
        .all()
    )

    return {
        "enabled": enabled,
        "cadence": cadence,
        "standings": standings,
        "recent_awards": recent_awards,
    }