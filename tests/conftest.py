from datetime import date, time

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import Appointment, Doctor, User
from config.config import TestConfig

PASSWORD = "Password123"
ALL_DAYS = "Mon,Tue,Wed,Thu,Fri,Sat,Sun"


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(role, email, name="Some User"):
    u = User(full_name=name, email=email, role=role, is_active=True,
             password=generate_password_hash(PASSWORD))
    db.session.add(u)
    db.session.commit()
    return u


def make_doctor(email="doc@test.com", name="Dr. One", spec="General"):
    u = make_user("doctor", email, name)
    d = Doctor(user_id=u.user_id, specialization=spec, working_days=ALL_DAYS,
               start_time=time(9, 0), end_time=time(13, 0))
    db.session.add(d)
    db.session.commit()
    return d


def make_appt(doctor, patient, on_date=None, at=time(9, 0), status="Booked"):
    a = Appointment(doctor_id=doctor.doctor_id, patient_id=patient.user_id,
                    appointment_date=on_date or date.today(), appointment_time=at,
                    status=status)
    db.session.add(a)
    db.session.commit()
    return a


@pytest.fixture
def world(app):
    """Two doctors, three patients, a receptionist and an admin."""
    class W: pass
    w = W()
    w.doc1 = make_doctor("doc1@test.com", "Dr. One", "Cardiology")
    w.doc2 = make_doctor("doc2@test.com", "Dr. Two", "Dermatology")
    w.p1 = make_user("patient", "p1@test.com", "Patient A")
    w.p2 = make_user("patient", "p2@test.com", "Patient B")
    w.p3 = make_user("patient", "p3@test.com", "Patient C")
    w.recep = make_user("receptionist", "rec@test.com", "Rita Reception")
    w.admin = make_user("admin", "admin@test.com", "Admin")
    return w


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", data={"email": email, "password": password})
