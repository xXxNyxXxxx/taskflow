from flask import render_template
from flask_login import current_user
from app.blueprints.analytics import analytics_bp
from app.services.analytics_service import build_workspace_analytics
from app.utils.decorators import role_required


@analytics_bp.get("/")
@role_required("super_admin", "project_lead")
def index():
    report = build_workspace_analytics(current_user.organization_id)
    return render_template("analytics/index.html", report=report)