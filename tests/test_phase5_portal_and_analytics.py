from datetime import date, timedelta
from app.models import Organization, User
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

    admin = User(
        organization_id=org.id,
        email=f"admin@{slug}.dev",
        full_name="Nyx Admin",
        password_hash="x",
        role="super_admin",
        is_active=True,
    )
    lead = User(
        organization_id=org.id,
        email=f"lead@{slug}.dev",
        full_name="Camille Lead",
        password_hash="x",
        role="project_lead",
        is_active=True,
    )
    member = User(
        organization_id=org.id,
        email=f"member@{slug}.dev",
        full_name="Joey Member",
        password_hash="x",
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