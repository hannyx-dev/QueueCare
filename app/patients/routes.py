from datetime import date, datetime
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user

from app.extensions import db
from app.doctors import services as doctor_services
from app.models.doctor import Doctor
from app.models.appointment import Appointment
from app.models.user import User

patient = Blueprint("patient", __name__)


def patient_required(view_func):
    """Ensure the authenticated user has the patient role."""
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if current_user.role != "patient":
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped_view


def _parse_appointment_date(raw_date):
    """Parse YYYY-MM-DD date string and reject past dates."""
    if not raw_date:
        return None, "Please select an appointment date."
    try:
        parsed_date = datetime.strptime(raw_date.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None, "Invalid appointment date format."
    if parsed_date < date.today():
        return None, "Appointment date cannot be in the past."
    return parsed_date, None


def _has_doctor_slot_conflict(doctor_id, appt_date, appt_time, exclude_appointment_id=None):
    """Return True if the doctor already has a non-cancelled booking in this slot."""
    query = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.appointment_date == appt_date,
        Appointment.appointment_time == appt_time,
        Appointment.status != Appointment.STATUS_CANCELLED,
    )
    if exclude_appointment_id is not None:
        query = query.filter(Appointment.appointment_id != exclude_appointment_id)
    return query.first() is not None


def _has_patient_slot_conflict(patient_id, appt_date, appt_time, exclude_appointment_id=None):
    """Return True if the patient already has another active booking in this slot."""
    query = Appointment.query.filter(
        Appointment.patient_id == patient_id,
        Appointment.appointment_date == appt_date,
        Appointment.appointment_time == appt_time,
        Appointment.status != Appointment.STATUS_CANCELLED,
    )
    if exclude_appointment_id is not None:
        query = query.filter(Appointment.appointment_id != exclude_appointment_id)
    return query.first() is not None


def _get_owned_appointment(appointment_id):
    """Fetch an appointment or 404, and enforce patient ownership with 403."""
    appointment = db.get_or_404(Appointment, appointment_id)
    if appointment.patient_id != current_user.user_id:
        abort(403)
    return appointment


@patient.route("/dashboard")
@login_required
@patient_required
def dashboard():
    upcoming_appointments = (
        Appointment.query.filter(
            Appointment.patient_id == current_user.user_id,
            Appointment.status.in_(Appointment.ACTIVE_STATUSES),
        )
        .order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc())
        .limit(5)
        .all()
    )
    return render_template(
        "patient_dashboard.html",
        user=current_user,
        upcoming_appointments=upcoming_appointments,
    )


@patient.route("/profile", methods=["GET", "POST"])
@login_required
@patient_required
def profile():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        contact = request.form.get("contact", "").strip()

        if not full_name:
            flash("Full name is required.", "error")
            return redirect(url_for("patient.profile"))

        if len(full_name) > 100:
            flash("Full name cannot exceed 100 characters.", "error")
            return redirect(url_for("patient.profile"))

        if len(contact) > 20:
            flash("Contact number cannot exceed 20 characters.", "error")
            return redirect(url_for("patient.profile"))

        current_user.full_name = full_name
        current_user.contact = contact if contact else None

        db.session.commit()

        flash("Your profile has been updated successfully.", "success")
        return redirect(url_for("patient.profile"))

    return render_template("patient/profile.html", user=current_user)


@patient.route("/doctors")
@login_required
@patient_required
def doctor_directory():
    specialization = request.args.get("specialization", "").strip()

    query = Doctor.query.join(User).filter(User.is_active.is_(True))

    if specialization:
        query = query.filter(
            Doctor.specialization.ilike(f"%{specialization}%")
        )

    doctors = query.order_by(User.full_name).all()

    specializations = [
        row[0]
        for row in db.session.query(Doctor.specialization)
        .join(User)
        .filter(User.is_active.is_(True))
        .distinct()
        .order_by(Doctor.specialization)
        .all()
    ]

    return render_template(
        "patient/doctors.html",
        doctors=doctors,
        specializations=specializations,
        selected_specialization=specialization
    )


@patient.route("/appointments/book", methods=["GET", "POST"])
@login_required
@patient_required
def book_appointment():
    doctors = (
        Doctor.query.join(User)
        .filter(User.is_active.is_(True))
        .order_by(User.full_name)
        .all()
    )
    slot_choices = Appointment.get_slot_choices()
    min_date = date.today().isoformat()

    selected_doctor_id = request.args.get("doctor_id", "").strip()
    form_data = {
        "doctor_id": selected_doctor_id,
        "appointment_date": "",
        "appointment_time": "",
        "reason": "",
    }

    if request.method == "POST":
        raw_doctor_id = request.form.get("doctor_id", "").strip()
        raw_date = request.form.get("appointment_date", "").strip()
        raw_time = request.form.get("appointment_time", "").strip()
        reason = request.form.get("reason", "").strip()

        form_data = {
            "doctor_id": raw_doctor_id,
            "appointment_date": raw_date,
            "appointment_time": raw_time,
            "reason": reason,
        }

        doctor = None
        if raw_doctor_id.isdigit():
            doctor = (
                Doctor.query.join(User)
                .filter(
                    Doctor.doctor_id == int(raw_doctor_id),
                    User.is_active.is_(True),
                )
                .first()
            )

        error = None
        parsed_date = None
        parsed_time = None

        if not doctor:
            error = "Please select an available doctor."
        else:
            parsed_date, error = _parse_appointment_date(raw_date)

        if not error:
            parsed_time = Appointment.parse_slot(raw_time)
            if doctor.start_time and doctor.end_time:
                valid_slots = doctor_services.generate_slots(doctor, parsed_date)
                if not parsed_time or parsed_time not in valid_slots:
                    error = "Selected time slot is outside the doctor's available working days or hours."
            elif not parsed_time or parsed_time not in Appointment.TIME_SLOTS:
                error = "Please select a valid 30-minute time slot between 09:00 AM and 04:30 PM."

        if not error and len(reason) > 255:
            error = "Reason for visit cannot exceed 255 characters."

        if not error and _has_doctor_slot_conflict(doctor.doctor_id, parsed_date, parsed_time):
            error = "This time slot is already booked for the selected doctor. Please choose another slot."

        if not error and _has_patient_slot_conflict(current_user.user_id, parsed_date, parsed_time):
            error = "You already have an appointment scheduled at this date and time."

        if error:
            flash(error, "error")
            return render_template(
                "patient/book_appointment.html",
                doctors=doctors,
                slot_choices=slot_choices,
                min_date=min_date,
                form_data=form_data,
            )

        appointment = Appointment(
            patient_id=current_user.user_id,
            doctor_id=doctor.doctor_id,
            appointment_date=parsed_date,
            appointment_time=parsed_time,
            reason=reason if reason else None,
            status=Appointment.STATUS_SCHEDULED,
        )
        db.session.add(appointment)
        db.session.commit()

        flash("Appointment booked successfully.", "success")
        return redirect(url_for("patient.appointments"))

    return render_template(
        "patient/book_appointment.html",
        doctors=doctors,
        slot_choices=slot_choices,
        min_date=min_date,
        form_data=form_data,
    )


@patient.route("/appointments")
@login_required
@patient_required
def appointments():
    upcoming_appointments = (
        Appointment.query.filter(
            Appointment.patient_id == current_user.user_id,
            Appointment.status.in_(Appointment.ACTIVE_STATUSES),
        )
        .order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc())
        .all()
    )

    past_appointments = (
        Appointment.query.filter(
            Appointment.patient_id == current_user.user_id,
            Appointment.status.in_(Appointment.HISTORY_STATUSES),
        )
        .order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc())
        .all()
    )

    return render_template(
        "patient/appointments.html",
        upcoming_appointments=upcoming_appointments,
        past_appointments=past_appointments,
    )


@patient.route("/appointments/<int:appointment_id>/cancel", methods=["POST"])
@login_required
@patient_required
def cancel_appointment(appointment_id):
    appointment = _get_owned_appointment(appointment_id)

    if not appointment.can_modify:
        flash("Only scheduled appointments can be cancelled.", "error")
        return redirect(url_for("patient.appointments"))

    appointment.status = Appointment.STATUS_CANCELLED
    db.session.commit()

    flash("Appointment cancelled successfully.", "success")
    return redirect(url_for("patient.appointments"))


@patient.route("/appointments/<int:appointment_id>/reschedule", methods=["GET", "POST"])
@login_required
@patient_required
def reschedule_appointment(appointment_id):
    appointment = _get_owned_appointment(appointment_id)

    if not appointment.can_modify:
        flash("Only scheduled appointments can be rescheduled.", "error")
        return redirect(url_for("patient.appointments"))

    slot_choices = Appointment.get_slot_choices()
    min_date = date.today().isoformat()
    form_data = {
        "appointment_date": appointment.appointment_date.isoformat(),
        "appointment_time": appointment.appointment_time.strftime("%H:%M"),
    }

    if request.method == "POST":
        raw_date = request.form.get("appointment_date", "").strip()
        raw_time = request.form.get("appointment_time", "").strip()
        form_data = {
            "appointment_date": raw_date,
            "appointment_time": raw_time,
        }

        error = None
        parsed_date = None
        parsed_time = None

        if not appointment.doctor or not appointment.doctor.is_available:
            error = "This doctor is no longer available for rescheduling."
        else:
            parsed_date, error = _parse_appointment_date(raw_date)

        if not error:
            parsed_time = Appointment.parse_slot(raw_time)
            if appointment.doctor.start_time and appointment.doctor.end_time:
                valid_slots = doctor_services.generate_slots(appointment.doctor, parsed_date)
                if not parsed_time or parsed_time not in valid_slots:
                    error = "Selected time slot is outside the doctor's available working days or hours."
            elif not parsed_time or parsed_time not in Appointment.TIME_SLOTS:
                error = "Please select a valid 30-minute time slot between 09:00 AM and 04:30 PM."

        if not error and _has_doctor_slot_conflict(
            appointment.doctor_id,
            parsed_date,
            parsed_time,
            exclude_appointment_id=appointment.appointment_id,
        ):
            error = "This time slot is already booked for the selected doctor. Please choose another slot."

        if not error and _has_patient_slot_conflict(
            current_user.user_id,
            parsed_date,
            parsed_time,
            exclude_appointment_id=appointment.appointment_id,
        ):
            error = "You already have another appointment scheduled at this date and time."

        if error:
            flash(error, "error")
            return render_template(
                "patient/reschedule_appointment.html",
                appointment=appointment,
                slot_choices=slot_choices,
                min_date=min_date,
                form_data=form_data,
            )

        appointment.appointment_date = parsed_date
        appointment.appointment_time = parsed_time
        db.session.commit()

        flash("Appointment rescheduled successfully.", "success")
        return redirect(url_for("patient.appointments"))

    return render_template(
        "patient/reschedule_appointment.html",
        appointment=appointment,
        slot_choices=slot_choices,
        min_date=min_date,
        form_data=form_data,
    )
