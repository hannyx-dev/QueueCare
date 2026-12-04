from datetime import datetime, time, timezone
from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Appointment(db.Model):
    __tablename__ = "appointments"

    STATUS_SCHEDULED = "scheduled"
    STATUS_CHECKED_IN = "checked_in"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    ACTIVE_STATUSES = (
        STATUS_SCHEDULED,
        STATUS_CHECKED_IN,
        STATUS_IN_PROGRESS,
    )
    HISTORY_STATUSES = (
        STATUS_COMPLETED,
        STATUS_CANCELLED,
    )
    VALID_STATUSES = ACTIVE_STATUSES + HISTORY_STATUSES

    # Fixed 30-minute clinic slots from 09:00 AM to 04:30 PM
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
        default=STATUS_SCHEDULED,
        index=True,
    )
    queue_number = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    patient = db.relationship("User", backref=db.backref("appointments", lazy=True))
    doctor = db.relationship("Doctor", backref=db.backref("appointments", lazy=True))

    @classmethod
    def get_slot_choices(cls):
        """Return (value, label) tuples for fixed 30-minute clinic slots."""
        return [
            (slot.strftime("%H:%M"), slot.strftime("%I:%M %p"))
            for slot in cls.TIME_SLOTS
        ]

    @classmethod
    def parse_slot(cls, value):
        """Parse an HH:MM string and return a valid slot time object, or None."""
        if not value:
            return None
        try:
            parsed = datetime.strptime(value.strip(), "%H:%M").time()
        except ValueError:
            return None
        return parsed if parsed in cls.TIME_SLOTS else None

    @property
    def formatted_time(self):
        return self.appointment_time.strftime("%I:%M %p")

    @property
    def can_modify(self):
        return self.status == self.STATUS_SCHEDULED

    def __repr__(self):
        return (
            f"<Appointment {self.appointment_id} "
            f"patient={self.patient_id} doctor={self.doctor_id} "
            f"{self.appointment_date} {self.appointment_time} ({self.status})>"
        )
