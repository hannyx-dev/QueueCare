"""Check-in and queue business logic (Zehra)."""
from datetime import date

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import aliased, joinedload

from app.errors import ServiceError
from app.extensions import db
from app.models import Appointment, Doctor, Queue, User
from app.models.constants import (BOOKED, CANCELLED, CHECKED_IN, COMPLETED, IN_PROGRESS,
                                  QUEUE_STATUSES, SKIPPED, WAITING)

# Allowed queue status transitions
TRANSITIONS = {
    WAITING: {IN_PROGRESS, SKIPPED},
    IN_PROGRESS: {COMPLETED, WAITING},
    SKIPPED: {WAITING},
    COMPLETED: set(),
}
# Rule 9 (queue status and appointment status stay consistent).
# Appointments have no "Skipped" status, so a skipped patient stays "Checked In".
APPOINTMENT_STATUS_FOR = {
    WAITING: CHECKED_IN,
    IN_PROGRESS: IN_PROGRESS,
    COMPLETED: COMPLETED,
    SKIPPED: CHECKED_IN,
}
DB_ERROR = "A database error occurred and nothing was saved. Please try again."


def check_in(appointment_id, on_date=None):
    """Check a booked appointment in and give it the next queue number
    for that doctor on that day. Returns the new Queue row."""
    on_date = on_date or date.today()

    for _ in range(3):  # retry if two check-ins race for the same number
        try:
            appt = db.session.get(Appointment, appointment_id)
            if appt is None:
                raise ServiceError("Appointment not found.")
            if appt.status == CANCELLED:
                raise ServiceError("Cancelled appointments cannot be checked in.")
            if appt.status != BOOKED or appt.queue_entry is not None:
                raise ServiceError("This patient has already been checked in.")
            if appt.appointment_date != on_date:
                raise ServiceError("Only today's appointments can be checked in.")

            last = (db.session.query(func.max(Queue.queue_number))
                    .filter_by(doctor_id=appt.doctor_id, queue_date=on_date)
                    .scalar() or 0)
            entry = Queue(appointment_id=appt.appointment_id, doctor_id=appt.doctor_id,
                          queue_number=last + 1, queue_date=on_date, status=WAITING)
            appt.status = CHECKED_IN
            db.session.add(entry)
            db.session.commit()
            return entry
        except IntegrityError:
            db.session.rollback()
        except ServiceError:
            db.session.rollback()
            raise
        except SQLAlchemyError:
            db.session.rollback()
            raise ServiceError(DB_ERROR)
    raise ServiceError("Could not assign a queue number. Please try again.")


def update_queue_status(queue_id, new_status):
    """Change a queue entry's status and keep the appointment status in sync."""
    if new_status not in QUEUE_STATUSES:
        raise ServiceError("Invalid queue status.")
    try:
        entry = db.session.get(Queue, queue_id)
        if entry is None:
            raise ServiceError("Queue entry not found.")
        if new_status == entry.status:
            raise ServiceError(f"Patient is already marked {new_status}.")
        if new_status not in TRANSITIONS[entry.status]:
            raise ServiceError(f"A patient who is {entry.status} cannot be marked {new_status}.")
        if new_status == IN_PROGRESS:
            busy = (db.session.query(Queue)
                    .filter_by(doctor_id=entry.doctor_id, queue_date=entry.queue_date,
                               status=IN_PROGRESS).first())
            if busy:
                raise ServiceError("This doctor is already seeing another patient.")
        entry.status = new_status
        entry.appointment.status = APPOINTMENT_STATUS_FOR[new_status]
        db.session.commit()
        return entry
    except ServiceError:
        db.session.rollback()
        raise
    except SQLAlchemyError:
        db.session.rollback()
        raise ServiceError(DB_ERROR)


def build_queue_board(on_date=None, doctor_id=None):
    """One block per doctor: entries in number order, who is being served, who is next."""
    on_date = on_date or date.today()
    query = (db.session.query(Queue)
             .options(joinedload(Queue.appointment).joinedload(Appointment.patient),
                      joinedload(Queue.doctor).joinedload(Doctor.user))
             .filter(Queue.queue_date == on_date))
    if doctor_id is not None:
        query = query.filter(Queue.doctor_id == doctor_id)
    entries = query.order_by(Queue.doctor_id, Queue.queue_number).all()

    blocks = {}
    for e in entries:
        block = blocks.setdefault(e.doctor_id, {"doctor": e.doctor, "entries": [],
                                                "serving": None, "next": None})
        block["entries"].append(e)
        if e.status == IN_PROGRESS and block["serving"] is None:
            block["serving"] = e
        if e.status == WAITING and block["next"] is None:
            block["next"] = e
    return list(blocks.values())


def search_appointments(term="", on_date=None):
    """Appointments for a day, optionally filtered by patient/doctor name or appointment ID."""
    on_date = on_date or date.today()
    patient, doc_user = aliased(User), aliased(User)
    query = (db.session.query(Appointment)
             .join(patient, Appointment.patient_id == patient.user_id)
             .join(Doctor, Appointment.doctor_id == Doctor.doctor_id)
             .join(doc_user, Doctor.user_id == doc_user.user_id)
             .options(joinedload(Appointment.patient),
                      joinedload(Appointment.doctor).joinedload(Doctor.user))
             .filter(Appointment.appointment_date == on_date))
    term = (term or "").strip()
    if term:
        conditions = [patient.full_name.ilike(f"%{term}%"),
                      doc_user.full_name.ilike(f"%{term}%")]
        if term.isdigit():
            conditions.append(Appointment.appointment_id == int(term))
        query = query.filter(or_(*conditions))
    return query.order_by(Appointment.appointment_time, Appointment.appointment_id).all()
