
from app.extensions import db


class Doctor(db.Model):
    __tablename__ = "doctors"

    doctor_id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(db.String(100), nullable=False)

    specialization = db.Column(db.String(100), nullable=False)

    qualification = db.Column(db.String(150), nullable=True)

    experience_years = db.Column(db.Integer, nullable=True)

    contact = db.Column(db.String(20), nullable=True)

    email = db.Column(db.String(120), unique=True, nullable=False)

    consultation_fee = db.Column(db.Numeric(10, 2), nullable=True)

    bio = db.Column(db.Text, nullable=True)

    is_available = db.Column(db.Boolean, default=True, nullable=False)

    def __repr__(self):
        return f"<Doctor {self.full_name}>"
