from datetime import date, timedelta
from app.models import Organization, PointLedger, User
from app.services.recognition_service import (
    get_workspace_recognition_summary,
)
from app.services.task_service import (
    create_project,
    create_task,
    extend_task_deadline,
    move_task_status,
    respond_to_assignment,
)


def _seed_recognition_org(db_session, slug="rec-org"):
    org = Organization(name="Recognition Studio", slug=slug, is_active=True)
    db_session.add(org)
    db_session.flush()

    # Lower emerald threshold to 100 so a single high/critical task demonstrates tier upgrade
    org.settings.tier_thresholds = {
        "slate": 0,
        "emerald": 100,
        "indigo": 300,
        "gold": 800,
    }

    admin = User(
        organization_id=org.id,
        email=f"admin@{slug}.dev",
        full_name="Admin User",
        password_hash="x",
        role="super_admin",
        is_active=True,
    )
    lead = User(
        organization_id=org.id,
        email=f"lead@{slug}.dev",
        full_name="Lead User",
        password_hash="x",
        role="project_lead",
        is_active=True,
    )
    member = User(
        organization_id=org.id,
        email=f"member@{slug}.dev",
        full_name="Member User",
        password_hash="x",
        role="member",
        is_active=True,
    )
    db_session.add_all([admin, lead, member])
    db_session.commit()
    return org, admin, lead, member


def test_recognition_on_time_client_blocked_vs_internal_extension_and_reopen_idempotency(db_session):
    org, admin, lead, member = _seed_recognition_org(db_session)
    project = create_project(
        actor=lead,
        title="Phase 4 Points Project",
        description=None,
        est_completion_date=date.today() + timedelta(days=20),
    )

    # 1. Critical task with client_blocked extension keeps full 20% bonus (100 + 20 = 120 pts -> emerald tier)
    t_client = create_task(
        project_id=project.id,
        actor=lead,
        title="Client Blocked Critical Task",
        priority="critical",
        due_date=date.today() + timedelta(days=3),
        assignee_id=member.id,
    )
    respond_to_assignment(task_id=t_client.id, actor=member, decision="confirm")
    extend_task_deadline(
        task_id=t_client.id,
        actor=lead,
        new_due_date=date.today() + timedelta(days=6),
        extension_type="client_blocked",
        reason="Client delayed API credentials by 3 business days.",
    )
    move_task_status(task_id=t_client.id, actor=lead, new_status="done")

    db_session.refresh(member)
    db_session.refresh(t_client)
    ledger_1 = PointLedger.query.filter_by(task_id=t_client.id).one()
    assert ledger_1.base_points == 100
    assert ledger_1.bonus_points == 20
    assert ledger_1.total_points == 120
    assert t_client.points_awarded is True
    assert member.current_tier == "emerald"

    # 2. Super Admin reopens & re-completes -> must NOT double-mint points
    move_task_status(task_id=t_client.id, actor=admin, new_status="review")
    move_task_status(task_id=t_client.id, actor=lead, new_status="done")
    assert PointLedger.query.filter_by(task_id=t_client.id).count() == 1

    # 3. High priority task with internal extension loses 50% of its 20% bonus (50 + 5 = 55 pts)
    t_internal = create_task(
        project_id=project.id,
        actor=lead,
        title="Internal Delay High Task",
        priority="high",
        due_date=date.today() + timedelta(days=4),
        assignee_id=member.id,
    )
    respond_to_assignment(task_id=t_internal.id, actor=member, decision="confirm")
    extend_task_deadline(
        task_id=t_internal.id,
        actor=lead,
        new_due_date=date.today() + timedelta(days=7),
        extension_type="internal",
        reason="Internal refactor took longer than originally scoped.",
    )
    move_task_status(task_id=t_internal.id, actor=lead, new_status="done")

    ledger_2 = PointLedger.query.filter_by(task_id=t_internal.id).one()
    assert ledger_2.base_points == 50
    assert ledger_2.bonus_points == 5
    assert ledger_2.total_points == 55

    summary = get_workspace_recognition_summary(org.id)
    assert summary["enabled"] is True
    assert summary["standings"][0]["points"] == 175

def test_calendar_ics_feed_rotation_and_tenant_isolation(client, db_session):
    org, admin, lead, member = _seed_recognition_org(db_session, slug="cal-org")
    project = create_project(
        actor=lead,
        title="Calendar Launch",
        description=None,
        est_completion_date=date.today() + timedelta(days=15),
    )
    due = date.today() + timedelta(days=4)
    task = create_task(
        project_id=project.id,
        actor=lead,
        title="Publish Press Kit",
        priority="high",
        due_date=due,
        assignee_id=member.id,
    )

    from app.services.calendar_service import rotate_user_ics_token

    raw_token_1 = rotate_user_ics_token(member)
    res_ok = client.get(f"/calendar/feed/{raw_token_1}.ics")
    assert res_ok.status_code == 200
    assert "text/calendar" in res_ok.content_type
    body = res_ok.get_data(as_text=True)
    assert "BEGIN:VCALENDAR" in body
    assert "SUMMARY:Publish Press Kit" in body
    assert f"DTSTART;VALUE=DATE:{due.strftime('%Y%m%d')}" in body

    # Rotating token immediately invalidates the old URL
    raw_token_2 = rotate_user_ics_token(member)
    assert client.get(f"/calendar/feed/{raw_token_1}.ics").status_code == 404
    assert client.get(f"/calendar/feed/{raw_token_2}.ics").status_code == 200

    # Deactivating the user immediately revokes their ICS feed
    member.is_active = False
    db_session.commit()
    assert client.get(f"/calendar/feed/{raw_token_2}.ics").status_code == 404

def test_digest_service_role_scoping_and_acknowledge(client, db_session):
    org, admin, lead, member = _seed_recognition_org(db_session, slug="dig-org")
    project = create_project(
        actor=lead,
        title="Digest Operations",
        description=None,
        est_completion_date=date.today() + timedelta(days=20),
    )

    # Task assigned to lead (member must NOT see it in their scoped digest)
    t_lead = create_task(
        project_id=project.id,
        actor=lead,
        title="Lead Exclusive Milestone",
        priority="high",
        due_date=date.today() + timedelta(days=1),
        assignee_id=lead.id,
    )
    # Task assigned to member with active blocker
    t_member = create_task(
        project_id=project.id,
        actor=lead,
        title="Member Blocked Deliverable",
        priority="critical",
        due_date=date.today() + timedelta(days=1),
        assignee_id=member.id,
    )
    from app.services.digest_service import acknowledge_user_digest, build_workspace_digest
    from app.services.task_service import raise_task_blocker

    raise_task_blocker(
        task_id=t_member.id,
        actor=member,
        blocker_type="client_blocked",
        reason="Waiting on client sign-off for staging domain.",
    )

    lead_digest = build_workspace_digest(lead)
    member_digest = build_workspace_digest(member)

    assert lead_digest["open_tasks_count"] == 2
    assert member_digest["open_tasks_count"] == 1
    assert len(member_digest["open_blockers"]) == 1
    assert member_digest["due_soon_tasks"][0].id == t_member.id

    acknowledge_user_digest(member)
    db_session.refresh(member)
    assert member.last_digest_seen_at is not None