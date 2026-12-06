from app.extensions import db


class Doctor(db.Model):
    __tablename__ = "doctors"

    doctor_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id"),
        unique=True,
        nullable=False,
    )
    specialization = db.Column(db.String(100), nullable=False)
    working_days = db.Column(db.String(50), nullable=False, default="")  # "Mon,Tue,Wed"
    start_time = db.Column(db.Time, nullable=True)
    end_time = db.Column(db.Time, nullable=True)

    # Optional extended profile metadata
    qualification = db.Column(db.String(150), nullable=True)
    experience_years = db.Column(db.Integer, nullable=True)
    consultation_fee = db.Column(db.Numeric(10, 2), nullable=True)
    bio = db.Column(db.Text, nullable=True)

    user = db.relationship(
        "User",
        backref=db.backref("doctor_profile", uselist=False),
    )

    @property
    def name(self):
        return self.user.full_name

    @property
    def full_name(self):
        return self.user.full_name

    @property
    def email(self):
        return self.user.email

    @property
    def contact(self):
        return self.user.contact

    @property
    def is_available(self):
        return self.user.is_active

    @is_available.setter
    def is_available(self, value):
        self.user.is_active = bool(value)

    @property
    def days_list(self):
        return [d for d in self.working_days.split(",") if d]

    def __repr__(self):
        return f"<Doctor {self.full_name}>"
