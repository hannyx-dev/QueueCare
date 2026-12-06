from datetime import date, datetime

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)
from flask_login import current_user

from app.auth.decorators import role_required
from app.errors import ForbiddenError, ServiceError
from app.extensions import db
from app.doctors import services
from app.models import Doctor
from app.models.constants import COMPLETED, IN_PROGRESS

doctors_bp = Blueprint("doctors", __name__)
STAFF = ("admin", "receptionist", "doctor")


def _own_doctor():
    doctor = db.session.query(Doctor).filter_by(user_id=current_user.user_id).first()
    if doctor is None:
        abort(403)
    return doctor


def _date_arg():
    raw = request.values.get("date")
    if not raw:
        return date.today()
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        flash("That date isn't valid, so today's schedule is shown.", "warning")
        return date.today()


# ------------------------------------------------------------ /doctors/ (admin)
@doctors_bp.route("/doctors/")
@role_required(*STAFF)
def list_doctors():
    return render_template("doctors/list.html", doctors=services.list_doctors())


@doctors_bp.route("/doctors/<int:doctor_id>")
@role_required(*STAFF)
def view_doctor(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)
    return render_template("doctors/profile.html", doctor=doctor, weekdays=services.WEEKDAYS)


@doctors_bp.route("/doctors/add", methods=["GET", "POST"])
@role_required("admin")
def add_doctor():
    form = {}
    if request.method == "POST":
        form = request.form.to_dict()
        form["working_days"] = request.form.getlist("working_days")
        try:
            doctor = services.create_doctor(form)
            flash(f"Dr. {doctor.name} was added.", "success")
            return redirect(url_for("doctors.view_doctor", doctor_id=doctor.doctor_id))
        except ServiceError as exc:
            flash(str(exc), "danger")
    return render_template("doctors/form.html", doctor=None, form=form,
                           weekdays=services.WEEKDAYS)


@doctors_bp.route("/doctors/<int:doctor_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_doctor(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)
    form = {}
    if request.method == "POST":
        form = request.form.to_dict()
        try:
            services.update_doctor(doctor, form)
            flash("Doctor details were updated.", "success")
            return redirect(url_for("doctors.view_doctor", doctor_id=doctor_id))
        except ServiceError as exc:
            flash(str(exc), "danger")
    return render_template("doctors/form.html", doctor=doctor, form=form,
                           weekdays=services.WEEKDAYS)


@doctors_bp.route("/doctors/<int:doctor_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_doctor(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)
    try:
        services.set_active(doctor, not doctor.user.is_active)
        state = "activated" if doctor.user.is_active else "deactivated"
        flash(f"Dr. {doctor.name} was {state}.", "success")
    except ServiceError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("doctors.list_doctors"))


# ------------------------------------------------------------ /doctor/* (doctor)
@doctors_bp.route("/doctor/dashboard")
@role_required("doctor")
def doctor_dashboard():
    doctor = _own_doctor()
    stats = services.dashboard_stats(doctor)
    return render_template("doctors/dashboard.html", doctor=doctor, stats=stats, today=date.today())


@doctors_bp.route("/doctor/availability", methods=["GET", "POST"])
@role_required("doctor")
def doctor_availability():
    doctor = _own_doctor()
    if request.method == "POST":
        try:
            services.update_availability(doctor, request.form.getlist("working_days"),
                                         request.form.get("start_time"),
                                         request.form.get("end_time"))
            flash("Your availability was updated.", "success")
            return redirect(url_for("doctors.doctor_availability"))
        except ServiceError as exc:
            flash(str(exc), "danger")
    return render_template("doctors/availability.html", doctor=doctor,
                           weekdays=services.WEEKDAYS)


@doctors_bp.route("/doctor/schedule")
@role_required("doctor")
def doctor_schedule():
    doctor = _own_doctor()
    on_date = _date_arg()
    return render_template("doctors/schedule.html", doctor=doctor, on_date=on_date,
                           appointments=services.get_schedule(doctor, on_date),
                           IN_PROGRESS=IN_PROGRESS, COMPLETED=COMPLETED)


@doctors_bp.route("/doctor/appointments/<int:appointment_id>/status", methods=["POST"])
@role_required("doctor")
def update_consultation(appointment_id):
    doctor = _own_doctor()
    try:
        services.update_consultation_status(doctor, appointment_id,
                                            request.form.get("status", ""))
        flash("Consultation status updated.", "success")
    except ForbiddenError:
        abort(403)
    except ServiceError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("doctors.doctor_schedule", date=request.form.get("date", "")))
