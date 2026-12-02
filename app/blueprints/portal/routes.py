from flask import abort, make_response, render_template
from app.blueprints.portal import portal_bp
from app.services.share_service import resolve_client_portal_payload


@portal_bp.get("/<raw_token>")
def view(raw_token: str):
    payload = resolve_client_portal_payload(raw_token)
    if payload is None:
        abort(404)

    response = make_response(render_template("portal/view.html", portal=payload))
    response.headers["Cache-Control"] = "no-store, max-age=0"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response