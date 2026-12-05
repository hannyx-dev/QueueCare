
from flask import Flask, redirect, url_for
from flask_login import current_user
from config import Config
from app.extensions import db, login_manager, csrf


def create_app(test_config=None):
    app = Flask(__name__)

    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"

    from app.models.user import User
    from app.models.doctor import Doctor
    from app.models.appointment import Appointment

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

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            if current_user.role == "patient":
                return redirect(url_for("patient.dashboard"))
            if current_user.role == "admin":
                return redirect(url_for("admin.dashboard"))

        return redirect(url_for("auth.login"))

    return app
