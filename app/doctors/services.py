"""Doctor management, availability, schedule and consultation logic (Zehra)."""
import re
from datetime import date, datetime, timedelta

from flask import current_app
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload
from werkzeug.security import generate_password_hash

from app.errors import ForbiddenError, ServiceError
from app.extensions import db
from app.models import Appointment, Doctor, User
from app.models.constants import (CANCELLED, CHECKED_IN, COMPLETED, IN_PROGRESS,
                                  WAITING)
from app.queue import services as queue_services

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9\- ]{7,15}$")
DB_ERROR = "A database error occurred and nothing was saved. Please try again."


# ---------------------------------------------------------------- validation
def parse_time(value):
    try:
        return datetime.strptime((value or "").strip(), "%H:%M").time()
    except ValueError:
        raise ServiceError("Enter times in HH:MM format, for example 09:00.")


def validate_availability(days, start, end):
    """Return (days_string, start_time, end_time) or raise ServiceError."""
    days = list(days or [])
    if not days:
        raise ServiceError("Select at least one working day.")
    if any(d not in WEEKDAYS for d in days):
        raise ServiceError("One or more working days are invalid.")
    start_t = start if hasattr(start, "hour") else parse_time(start)
    end_t = end if hasattr(end, "hour") else parse_time(end)
    if start_t >= end_t:
        raise ServiceError("The end time must be later than the start time.")
    minutes = current_app.config.get("SLOT_MINUTES", 30)
    span = datetime.combine(date.min, end_t) - datetime.combine(date.min, start_t)
    if span < timedelta(minutes=minutes):
        raise ServiceError(f"Working hours must allow at least one {minutes}-minute slot.")
    ordered = ",".join(d for d in WEEKDAYS if d in set(days))
    return ordered, start_t, end_t


def _clean_profile(data, *, creating):
    name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    spec = (data.get("specialization") or "").strip()
    contact = (data.get("contact") or "").strip()
    if not name:
        raise ServiceError("Full name is required.")
    if not EMAIL_RE.match(email):
        raise ServiceError("Enter a valid email address.")
    if not spec:
        raise ServiceError("Specialization is required.")
    if contact and not PHONE_RE.match(contact):
        raise ServiceError("Enter a valid contact number (7-15 digits).")
    if creating and len(data.get("password") or "") < 8:
        raise ServiceError("Password must be at least 8 characters.")
    return name, email, spec, contact


# ---------------------------------------------------------------- management
def list_doctors(active_only=False):
    q = db.session.query(Doctor).options(joinedload(Doctor.user)).join(User)
    if active_only:
        q = q.filter(User.is_active.is_(True))
    return q.order_by(User.full_name).all()


def create_doctor(data):
    name, email, spec, contact = _clean_profile(data, creating=True)
    days = data.get("working_days") or []
    has_hours = bool(data.get("start_time") or data.get("end_time") or days)
    if has_hours:
        days_str, start_t, end_t = validate_availability(
            days, data.get("start_time"), data.get("end_time"))
    else:
        days_str, start_t, end_t = "", None, None
    try:
        if db.session.query(User).filter_by(email=email).first():
            raise ServiceError("An account with this email already exists.")
        user = User(full_name=name, email=email, contact=contact or None, role="doctor",
                    password=generate_password_hash(data["password"]), is_active=True)
        db.session.add(user)
        db.session.flush()
        doctor = Doctor(user_id=user.user_id, specialization=spec,
                        working_days=days_str, start_time=start_t, end_time=end_t)
        db.session.add(doctor)
        db.session.commit()
        return doctor
    except ServiceError:
        db.session.rollback()
        raise
    except IntegrityError:
        db.session.rollback()
        raise ServiceError("An account with this email already exists.")
    except SQLAlchemyError:
        db.session.rollback()
        raise ServiceError(DB_ERROR)


def update_doctor(doctor, data):
    name, email, spec, contact = _clean_profile(data, creating=False)
    try:
        clash = (db.session.query(User)
                 .filter(User.email == email, User.user_id != doctor.user_id).first())
        if clash:
            raise ServiceError("Another account already uses this email.")
        doctor.user.full_name = name
        doctor.user.email = email
        doctor.user.contact = contact or None
        doctor.specialization = spec
        db.session.commit()
        return doctor
    except ServiceError:
        db.session.rollback()
        raise
    except IntegrityError:
        db.session.rollback()
        raise ServiceError("Another account already uses this email.")
    except SQLAlchemyError:
        db.session.rollback()
        raise ServiceError(DB_ERROR)


def set_active(doctor, active):
    try:
        doctor.user.is_active = bool(active)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise ServiceError(DB_ERROR)
    return doctor


def update_availability(doctor, days, start, end):
    days_str, start_t, end_t = validate_availability(days, start, end)
    try:
        doctor.working_days, doctor.start_time, doctor.end_time = days_str, start_t, end_t
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise ServiceError(DB_ERROR)
    return doctor


# ---------------------------------------------------------------- slots
def generate_slots(doctor, on_date):
    """All 30-minute start times the doctor works on `on_date` (empty if not working)."""
    if not doctor.user.is_active or not doctor.start_time or not doctor.end_time:
        return []
    if WEEKDAYS[on_date.weekday()] not in doctor.days_list:
        return []
    step = timedelta(minutes=current_app.config.get("SLOT_MINUTES", 30))
    slots = []
    cursor = datetime.combine(on_date, doctor.start_time)
    close = datetime.combine(on_date, doctor.end_time)
    while cursor + step <= close:
        slots.append(cursor.time())
        cursor += step
    return slots


def available_slots(doctor, on_date):
    """Slots not already taken. Hanniya's booking module should call this.
    Cancelled appointments free their slot."""
    taken = {a.appointment_time for a in db.session.query(Appointment).filter(
        Appointment.doctor_id == doctor.doctor_id,
        Appointment.appointment_date == on_date,
        Appointment.status != CANCELLED)}
    return [s for s in generate_slots(doctor, on_date) if s not in taken]


# ---------------------------------------------------------------- schedule
def get_schedule(doctor, on_date):
    return (db.session.query(Appointment)
            .options(joinedload(Appointment.patient))
            .filter(Appointment.doctor_id == doctor.doctor_id,
                    Appointment.appointment_date == on_date)
            .order_by(Appointment.appointment_time).all())


def dashboard_stats(doctor, on_date=None):
    on_date = on_date or date.today()
    appts = get_schedule(doctor, on_date)
    active = [a for a in appts if a.status != CANCELLED]
    current = next((a for a in active if a.status == IN_PROGRESS), None)
    waiting = sorted((a for a in active if a.status == CHECKED_IN and a.queue_entry
                      and a.queue_entry.status == WAITING),
                     key=lambda a: a.queue_entry.queue_number)
    return {
        "appointments": appts,
        "scheduled": len(active),
        "checked_in": sum(1 for a in active if a.status == CHECKED_IN),
        "completed": sum(1 for a in active if a.status == COMPLETED),
        "current": current,
        "next_up": waiting[0] if waiting else None,
    }


def update_consultation_status(doctor, appointment_id, new_status):
    """A doctor starts or completes a consultation on one of THEIR OWN appointments."""
    appt = db.session.get(Appointment, appointment_id)
    if appt is None:
        raise ServiceError("Appointment not found.")
    if appt.doctor_id != doctor.doctor_id:
        raise ForbiddenError("You can only update your own appointments.")
    if new_status not in (IN_PROGRESS, COMPLETED):
        raise ServiceError("Consultation status must be In Progress or Completed.")
    entry = appt.queue_entry
    if entry is None:
        raise ServiceError("The patient must be checked in first.")
    if new_status == IN_PROGRESS and appt.status != CHECKED_IN:
        raise ServiceError("Only a checked-in patient can start a consultation.")
    if new_status == COMPLETED and appt.status != IN_PROGRESS:
        raise ServiceError("Start the consultation before completing it.")
    queue_services.update_queue_status(entry.queue_id, new_status)
    return appt
