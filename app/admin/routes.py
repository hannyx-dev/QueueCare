from functools import wraps

from flask import Blueprint, render_template, redirect, url_for, flash, abort
from flask_login import login_required, current_user

from app.extensions import db
from app.models.user import User
from app.models.doctor import Doctor
from app.models.appointment import Appointment
from app.models.constants import BOOKED, CANCELLED, COMPLETED

admin = Blueprint("admin", __name__)


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view


@admin.route("/dashboard")
@admin_required
def dashboard():
    statistics = {
        "total_users": User.query.count(),
        "total_patients": User.query.filter_by(role="patient").count(),
        "total_doctors": Doctor.query.count(),
        "available_doctors": Doctor.query.join(User).filter(User.is_active.is_(True)).count(),
        "unavailable_doctors": Doctor.query.join(User).filter(User.is_active.is_(False)).count(),
        "total_appointments": Appointment.query.count(),
        "scheduled": Appointment.query.filter_by(status=BOOKED).count(),
        "completed": Appointment.query.filter_by(status=COMPLETED).count(),
        "cancelled": Appointment.query.filter_by(status=CANCELLED).count(),
    }

    return render_template("admin/dashboard.html", stats=statistics)


@admin.route("/doctors")
@admin_required
def doctors():
    doctor_list = Doctor.query.join(User).order_by(User.full_name).all()
    return render_template("admin/doctors.html", doctors=doctor_list)


@admin.route("/doctors/<int:doctor_id>/toggle", methods=["POST"])
@admin_required
def toggle_doctor(doctor_id):
    doctor = db.session.get(Doctor, doctor_id)

    if doctor is None:
        abort(404)

    doctor.is_available = not doctor.is_available
    db.session.commit()

    status = "available" if doctor.is_available else "unavailable"
    flash(f"{doctor.full_name} is now {status}.", "success")

    return redirect(url_for("admin.doctors"))


@admin.route("/appointments")
@admin_required
def appointments():
    appointment_list = (
        Appointment.query
        .order_by(Appointment.appointment_date.desc(),
                  Appointment.appointment_time.desc())
        .all()
    )

    return render_template(
        "admin/appointments.html",
        appointments=appointment_list
    )
