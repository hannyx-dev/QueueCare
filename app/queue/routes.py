from datetime import date, datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.auth.decorators import role_required
from app.errors import ServiceError
from app.extensions import db
from app.models import Doctor
from app.queue import services

queue_bp = Blueprint("queue", __name__)

BUTTON_LABELS = {"In Progress": "Start", "Completed": "Complete",
                 "Skipped": "Skip", "Waiting": "Return to waiting"}


@queue_bp.route("/receptionist/dashboard")
@role_required("receptionist", "admin")
def receptionist_dashboard():
    term = request.args.get("q", "").strip()
    today = date.today()
    return render_template("receptionist/dashboard.html", term=term, today=today,
                           appointments=services.search_appointments(term, today))


@queue_bp.route("/receptionist/check-in", methods=["POST"])
@role_required("receptionist", "admin")
def check_in():
    try:
        appointment_id = int(request.form.get("appointment_id", ""))
        entry = services.check_in(appointment_id)
        flash(f"{entry.appointment.patient.full_name} is checked in. "
              f"Queue number {entry.display_number}.", "success")
    except ValueError:
        flash("Select a valid appointment.", "danger")
    except ServiceError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("queue.receptionist_dashboard", q=request.form.get("q", "")))


@queue_bp.route("/queue/")
@role_required("receptionist", "admin", "doctor")
def view_queue():
    on_date = date.today()
    raw = request.args.get("date")
    if raw:
        try:
            on_date = datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            flash("That date isn't valid, so today's queue is shown.", "warning")
    doctor_id = None
    if current_user.role == "doctor":  # doctors only see their own queue
        own = db.session.query(Doctor).filter_by(user_id=current_user.user_id).first()
        if own is None:
            abort(403)
        doctor_id = own.doctor_id
    return render_template("queue/board.html", on_date=on_date,
                           blocks=services.build_queue_board(on_date, doctor_id),
                           transitions=services.TRANSITIONS, labels=BUTTON_LABELS,
                           can_update=current_user.role in ("receptionist", "admin"))


@queue_bp.route("/queue/update/<int:queue_id>", methods=["POST"])
@role_required("receptionist", "admin")
def update_queue(queue_id):
    entry = None
    try:
        entry = services.update_queue_status(queue_id, request.form.get("status", ""))
        flash(f"Queue {entry.display_number} is now {entry.status}.", "success")
    except ServiceError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("queue.view_queue", date=request.form.get("date", "")))
