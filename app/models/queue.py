from app.extensions import db
from app.models.constants import WAITING


class Queue(db.Model):
    __tablename__ = "queue"
    __table_args__ = (
        db.UniqueConstraint(
            "doctor_id",
            "queue_date",
            "queue_number",
            name="uq_queue_doctor_date_number",
        ),
    )

    queue_id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(
        db.Integer,
        db.ForeignKey("appointments.appointment_id"),
        unique=True,
        nullable=False,
    )
    doctor_id = db.Column(
        db.Integer,
        db.ForeignKey("doctors.doctor_id"),
        nullable=False,
    )
    queue_number = db.Column(db.Integer, nullable=False)
    queue_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default=WAITING)

    appointment = db.relationship(
        "Appointment",
        backref=db.backref("queue_entry", uselist=False),
    )
    doctor = db.relationship("Doctor")

    @property
    def display_number(self):
        return f"{self.queue_number:03d}"
