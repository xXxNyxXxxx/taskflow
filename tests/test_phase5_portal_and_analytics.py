from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from app.models import Organization, User
from app.services.analytics_service import build_workspace_analytics
from app.services.share_service import (
    create_project_share_link,
    revoke_project_share_link,
)
from app.services.task_service import (
    add_task_comment,
    create_project,
    create_task,
    raise_task_blocker,
)


def _seed_phase5_org(db_session, slug="p5-org"):
    org = Organization(name="Phase 5 Studio", slug=slug, is_active=True)
    db_session.add(org)
    db_session.flush()

    pw_hash = generate_password_hash("TestPass123!")
    admin = User(
        organization_id=org.id,
        email=f"admin@{slug}.dev",
        full_name="Nyx Admin",
        password_hash=pw_hash,
        role="super_admin",
        is_active=True,
    )
    lead = User(
        organization_id=org.id,
        email=f"lead@{slug}.dev",
        full_name="Camille Lead",
        password_hash=pw_hash,
        role="project_lead",
        is_active=True,
    )
    member = User(
        organization_id=org.id,
        email=f"member@{slug}.dev",
        full_name="Joey Member",
        password_hash=pw_hash,
        role="member",
        is_active=True,
    )
    db_session.add_all([admin, lead, member])
    db_session.commit()
    return org, admin, lead, member


def test_client_portal_redaction_rotation_revocation_and_tenant_toggle(client, db_session):
    org, admin, lead, member = _seed_phase5_org(db_session)
    project = create_project(
        actor=lead,
        title="Client Storefront Redesign",
        description="Public milestone tracker",
        est_completion_date=date.today() + timedelta(days=20),
    )
    task = create_task(
        project_id=project.id,
        actor=lead,
        title="Homepage Prototype",
        priority="high",
        due_date=date.today() + timedelta(days=5),
        assignee_id=member.id,
    )

    # Add an internal comment + internal blocker (must be REDACTED from client portal)
    add_task_comment(
        task_id=task.id,
        actor=member,
        body="SECRET_INTERNAL_NOTE: Refactoring messy CSS grid",
    )
    raise_task_blocker(
        task_id=task.id,
        actor=member,
        blocker_type="technical",
        reason="SECRET_TECH_HURDLE: Staging database lock",
    )
    # Add a client_blocked hurdle (MUST be visible to client)
    raise_task_blocker(
        task_id=task.id,
        actor=lead,
        blocker_type="client_blocked",
        reason="CLIENT_ACTION_NEEDED: Upload final brand vector logo",
    )

    _, token_1 = create_project_share_link(
        project_id=project.id,
        actor=lead,
        expires_in_days=14,
    )

    res = client.get(f"/portal/{token_1}")
    assert res.status_code == 200
    assert res.headers.get("X-Robots-Tag") == "noindex, nofollow"
    html = res.get_data(as_text=True)

    assert "Client Storefront Redesign" in html
    assert "Homepage Prototype" in html
    assert "CLIENT_ACTION_NEEDED: Upload final brand vector logo" in html
    # Strict privacy checks: zero internal leakage
    assert "SECRET_INTERNAL_NOTE" not in html
    assert "SECRET_TECH_HURDLE" not in html
    assert member.email not in html

    # Rotating link immediately invalidates token_1
    _, token_2 = create_project_share_link(
        project_id=project.id,
        actor=lead,
        expires_in_days=30,
    )
    assert client.get(f"/portal/{token_1}").status_code == 404
    assert client.get(f"/portal/{token_2}").status_code == 200

    # Disabling allow_client_share_links in workspace settings blocks even active tokens
    org.settings.allow_client_share_links = False
    db_session.commit()
    assert client.get(f"/portal/{token_2}").status_code == 404

    org.settings.allow_client_share_links = True
    db_session.commit()
    assert client.get(f"/portal/{token_2}").status_code == 200

    # Explicit revocation returns 404
    revoke_project_share_link(project_id=project.id, actor=lead)
    assert client.get(f"/portal/{token_2}").status_code == 404


def test_analytics_rbac_empty_workspace_safety_and_tenant_isolation(client, db_session):
    org_a, admin_a, lead_a, member_a = _seed_phase5_org(db_session, slug="ana-org-a")
    org_b, admin_b, lead_b, member_b = _seed_phase5_org(db_session, slug="ana-org-b")

    # Empty tenant must not raise ZeroDivisionError
    empty_report = build_workspace_analytics(org_b.id)
    assert empty_report["on_time_rate_pct"] is None
    assert empty_report["total_deliverables"] == 0

    # Seed work only in Tenant A
    proj_a = create_project(
        actor=lead_a,
        title="Tenant A Secret Roadmap",
        description=None,
        est_completion_date=date.today() + timedelta(days=15),
    )
    create_task(
        project_id=proj_a.id,
        actor=lead_a,
        title="Tenant A Deliverable",
        priority="high",
        due_date=date.today() + timedelta(days=5),
        assignee_id=member_a.id,
    )

    report_a = build_workspace_analytics(org_a.id)
    report_b = build_workspace_analytics(org_b.id)
    assert report_a["total_deliverables"] == 1
    assert report_b["total_deliverables"] == 0

    # Member is redirected back to dashboard (not /login and not /analytics)
    client.post(
        "/login",
        data={"email": member_a.email, "password": "TestPass123!"},
        follow_redirects=False,
    )
    res_member = client.get("/analytics/")
    assert res_member.status_code == 302
    assert "/login" not in (res_member.location or "")
    assert "/analytics" not in (res_member.location or "")

    # Project Lead gets 200 and sees only Tenant A metrics
    client.post("/logout", follow_redirects=False)
    client.post(
        "/login",
        data={"email": lead_a.email, "password": "TestPass123!"},
        follow_redirects=False,
    )
    res_lead = client.get("/analytics/")
    assert res_lead.status_code == 200
    assert "Tenant A Secret Roadmap" in res_lead.get_data(as_text=True)