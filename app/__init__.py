from flask import Flask, redirect, render_template, url_for
from flask_login import current_user
from sqlalchemy.exc import OperationalError

from app.extensions import csrf, db, login_manager
from config.config import Config


def create_app(test_config=None):
    app = Flask(__name__)

    if isinstance(test_config, dict):
        app.config.from_object(Config)
        app.config.update(test_config)
    elif test_config is not None:
        app.config.from_object(test_config)
    else:
        app.config.from_object(Config)

    if str(app.config.get("SQLALCHEMY_DATABASE_URI", "")).startswith("sqlite"):
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {}

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"

    from app.models import Appointment, Doctor, Queue, User  # noqa: F401

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    from app.auth import auth
    app.register_blueprint(auth, url_prefix="/auth")

    from app.patients import patient
    app.register_blueprint(patient, url_prefix="/patient")

    from app.admin import admin
    app.register_blueprint(admin, url_prefix="/admin")

    from app.doctors.routes import doctors_bp
    app.register_blueprint(doctors_bp)

    from app.queue.routes import queue_bp
    app.register_blueprint(queue_bp)

    @app.route("/")
    def home():
        if current_user.is_authenticated:
            target = {
                "patient": url_for("patient.dashboard"),
                "doctor": url_for("doctors.doctor_dashboard"),
                "receptionist": url_for("queue.receptionist_dashboard"),
                "admin": url_for("admin.dashboard"),
            }.get(current_user.role)
            if target:
                return redirect(target)
        return redirect(url_for("auth.login"))

    app.add_url_rule("/", endpoint="index", view_func=home)

    @app.template_filter("t12")
    def t12(value):
        return value.strftime("%I:%M %p").lstrip("0") if value else "-"

    @app.errorhandler(403)
    def forbidden(_):
        return render_template(
            "errors/error.html",
            code=403,
            message="You don't have permission to do that.",
        ), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template(
            "errors/error.html",
            code=404,
            message="We couldn't find that page.",
        ), 404

    @app.errorhandler(OperationalError)
    def db_down(_):
        db.session.rollback()
        return render_template(
            "errors/error.html",
            code=503,
            message="The database is unavailable right now. Please try again in a moment.",
        ), 503

    return app
