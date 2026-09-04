"""The application factory: config, extensions, blueprints. Nothing else.

This is the ONLY file that imports a blueprint. Blueprints never import each
other — if two modules need the same thing, it moves into services/.
"""

from __future__ import annotations

from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Config
from .extensions import db, migrate


def create_app(config: type[Config] = Config) -> Flask:
    config.check()

    app = Flask(__name__)
    app.config.from_object(config)

    # Render terminates TLS and forwards the real scheme in X-Forwarded-Proto.
    # Without this, request.is_secure reads False behind the proxy and the
    # session cookie would lose its Secure flag in production. One hop, because
    # there is exactly one proxy in front of the app.
    # GATED, and the gate is the point: ProxyFix trusts these headers from
    # whoever connects. Enabled everywhere, any client could send
    # X-Forwarded-Proto: https over plain http and make sign-in fail silently -
    # the identical bug that tying `secure` to app.debug caused, reached through
    # a header. On only where a trusted proxy really is in front.
    if app.config.get("BEHIND_PROXY"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    migrate.init_app(app, db)

    # Import for the side effect of registering every model on db.metadata.
    # Without this, `flask db migrate` generates a migration missing the tables
    # it never saw — and the gap surfaces on the deploy that matters.
    from . import models  # noqa: F401

    from .citizen.routes import bp as citizen_bp
    from .government.routes import bp as government_bp
    from .industry.routes import bp as industry_bp
    from .shared.routes import bp as shared_bp
    from .university.routes import bp as university_bp

    app.register_blueprint(shared_bp)
    app.register_blueprint(citizen_bp)
    app.register_blueprint(university_bp)
    app.register_blueprint(industry_bp)
    app.register_blueprint(government_bp)

    # base.html shows who is signed in on every screen, so `user` has to be in
    # every template's context. Done once here rather than remembered in
    # fifteen render_template calls.
    from .auth import guards

    # App-wide, so no route can forget it - same reasoning as only().
    app.before_request(guards.csrf_protect)
    app.after_request(guards.attach_csrf_cookie)

    from . import notifications
    from .models.shared import Region

    @app.context_processor
    def inject_user():
        me = guards.current_user()
        place_name = None
        if me and me.region_id:
            region = db.session.get(Region, me.region_id)
            place_name = region.name if region else None
        return {
            "user": me,
            "csrf_token": guards.csrf_token,
            "unread_count": notifications.unread_count(me.id) if me else 0,
            "place_name": place_name,
        }

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template(
            "error.html", code=403, icon_name="shield",
            heading="You do not have access to this page",
            message="This page belongs to a different role. Use the links in the top "
                    "bar to get to your own screens.",
        ), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            "error.html", code=404, icon_name="search",
            heading="That page was not found",
            message="The thing you were looking for does not exist, or has been removed.",
        ), 404

    @app.errorhandler(400)
    def bad_request(error):
        # Form-validation routes render their own 400 with a notice; this only
        # catches the bare ones (an expired CSRF token, a malformed request).
        msg = getattr(error, "description", "") or ""
        return render_template(
            "error.html", code=400, icon_name="alert",
            heading="That request could not be processed",
            message=msg if "expired" in msg.lower()
            else "Go back, reload the page, and try again.",
        ), 400

    @app.errorhandler(413)
    def too_large(_error):
        """A phone video over MAX_CONTENT_LENGTH, said in words.

        Werkzeug rejects the body before any route runs, so no screen can catch
        this itself — without a handler the person gets a raw server error page
        for doing the ordinary thing screen 3 invites them to do. "The interface
        must be understandable by someone who does not code" applies to the
        failure paths, not only to the happy one.
        """
        limit_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return render_template("too_large.html", limit_mb=limit_mb), 413

    return app
