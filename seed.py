"""Create tables and demo data:  python seed.py   (all demo passwords: Password123)"""
from datetime import date, time

from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import Appointment, Doctor, User

app = create_app()
with app.app_context():
    db.create_all()
    if db.session.query(User).count():
        raise SystemExit("Database already has data; nothing seeded.")
    pw = generate_password_hash("Password123")

    def user(name, email, role):
        u = User(full_name=name, email=email, password=pw, role=role, is_active=True)
        db.session.add(u)
        db.session.flush()
        return u

    user("Clinic Admin", "admin@queuecare.test", "admin")
    user("Rida Reception", "reception@queuecare.test", "receptionist")
    patients = [user(n, f"patient{i}@queuecare.test", "patient")
                for i, n in enumerate(["Ali Khan", "Sara Ahmed", "Bilal Raza"], 1)]
    doctors = []
    for name, email, spec in [("Dr. Ayesha Malik", "ayesha@queuecare.test", "Cardiology"),
                              ("Dr. Omar Siddiqui", "omar@queuecare.test", "Dermatology")]:
        d = Doctor(user_id=user(name, email, "doctor").user_id, specialization=spec,
                   working_days="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
                   start_time=time(9, 0), end_time=time(13, 0))
        db.session.add(d)
        doctors.append(d)
    db.session.flush()
    for i, p in enumerate(patients):
        db.session.add(Appointment(patient_id=p.user_id, doctor_id=doctors[i % 2].doctor_id,
                                   appointment_date=date.today(),
                                   appointment_time=time(9 + i, 0), status="Booked"))
    db.session.commit()
    print("Seeded. Logins: admin@/reception@/ayesha@/omar@queuecare.test  (Password123)")
