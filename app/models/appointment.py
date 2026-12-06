from datetime import datetime, time, timezone

from app.extensions import db
from app.models.constants import (
    APPOINTMENT_STATUSES,
    BOOKED,
    CANCELLED,
    CHECKED_IN,
    COMPLETED,
    IN_PROGRESS,
)


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Appointment(db.Model):
    __tablename__ = "appointments"

    STATUS_BOOKED = BOOKED
    STATUS_SCHEDULED = BOOKED  # alias for compatibility
    STATUS_CHECKED_IN = CHECKED_IN
    STATUS_IN_PROGRESS = IN_PROGRESS
    STATUS_COMPLETED = COMPLETED
    STATUS_CANCELLED = CANCELLED

    ACTIVE_STATUSES = (
        BOOKED,
        CHECKED_IN,
        IN_PROGRESS,
    )
    HISTORY_STATUSES = (
        COMPLETED,
        CANCELLED,
    )
    VALID_STATUSES = tuple(APPOINTMENT_STATUSES)

    # Default 30-minute clinic slots from 09:00 AM to 04:30 PM
    TIME_SLOTS = tuple(
        time(hour, minute)
        for hour in range(9, 17)
        for minute in (0, 30)
        if not (hour == 16 and minute > 30)
    )

    appointment_id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id"),
        nullable=False,
        index=True,
    )
    doctor_id = db.Column(
        db.Integer,
        db.ForeignKey("doctors.doctor_id"),
        nullable=False,
        index=True,
    )
    appointment_date = db.Column(db.Date, nullable=False, index=True)
    appointment_time = db.Column(db.Time, nullable=False)
    reason = db.Column(db.String(255), nullable=True)
    status = db.Column(
        db.String(20),
        nullable=False,
        default=BOOKED,
        index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    patient = db.relationship(
        "User",
        foreign_keys=[patient_id],
        backref=db.backref("appointments", lazy=True),
    )
    doctor = db.relationship(
        "Doctor",
        backref=db.backref("appointments", lazy=True),
    )

    @classmethod
    def get_slot_choices(cls):
        """Return (value, label) tuples for fixed 30-minute clinic slots."""
        return [
            (slot.strftime("%H:%M"), slot.strftime("%I:%M %p"))
            for slot in cls.TIME_SLOTS
        ]

    @classmethod
    def parse_slot(cls, value):
        """Parse an HH:MM string and return a time object, or None."""
        if not value:
            return None
        try:
            return datetime.strptime(value.strip(), "%H:%M").time()
        except ValueError:
            return None

    @property
    def formatted_time(self):
        return self.appointment_time.strftime("%I:%M %p")

    @property
    def can_modify(self):
        return self.status == BOOKED

    @property
    def queue_number(self):
        return self.queue_entry.queue_number if self.queue_entry else None

    def __repr__(self):
        return (
            f"<Appointment {self.appointment_id} "
            f"patient={self.patient_id} doctor={self.doctor_id} "
            f"{self.appointment_date} {self.appointment_time} ({self.status})>"
        )
