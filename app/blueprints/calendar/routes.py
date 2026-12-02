from flask import Response, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required
from app.blueprints.calendar import calendar_bp
from app.services.calendar_service import (
    build_user_ics_feed,
    get_workspace_schedule,
    resolve_user_by_ics_token,
    rotate_user_ics_token,
)


@calendar_bp.get("/")
@login_required
def index():
    year = request.args.get("year", type=int)
    month = request.args.get("month", type=int)
    schedule = get_workspace_schedule(user=current_user, year=year, month=month)

    # Pop one-time raw ICS URL from session right after generation/rotation
    fresh_ics_url = session.pop("fresh_ics_url", None)

    return render_template(
        "calendar/index.html",
        schedule=schedule,
        fresh_ics_url=fresh_ics_url,
    )


@calendar_bp.post("/token/rotate")
@login_required
def rotate_token():
    raw_token = rotate_user_ics_token(current_user)
    session["fresh_ics_url"] = url_for(
        "calendar.ics_feed", raw_token=raw_token, _external=True
    )
    flash(
        "Generated a new private calendar feed URL. Copy it now it is shown only once.",
        "success",
    )
    return redirect(url_for("calendar.index"))


@calendar_bp.get("/feed/<raw_token>.ics")
def ics_feed(raw_token: str):
    user = resolve_user_by_ics_token(raw_token)
    if user is None:
        abort(404)

    ics_body = build_user_ics_feed(user)
    return Response(
        ics_body,
        mimetype="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": 'inline; filename="taskflow-schedule.ics"',
            "Cache-Control": "no-store, max-age=0",
        },
    )