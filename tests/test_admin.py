
from datetime import date, time, timedelta
import unittest

from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.doctor import Doctor
from app.models.appointment import Appointment


class AdminTestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
        })

        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()

        db.create_all()

        self.admin = User(
            full_name="QueueCare Admin",
            email="admin@test.com",
            role="admin",
        )
        self.admin.set_password("password123")

        self.patient = User(
            full_name="Test Patient",
            email="patient@test.com",
            role="patient",
        )
        self.patient.set_password("password123")

        self.doctor_user = User(
            full_name="Dr. Ahmed Khan",
            email="doctor@test.com",
            role="doctor",
            is_active=True,
        )
        self.doctor_user.set_password("password123")

        db.session.add_all([
            self.admin,
            self.patient,
            self.doctor_user,
        ])
        db.session.flush()

        self.doctor = Doctor(
            user_id=self.doctor_user.user_id,
            specialization="Cardiology",
        )

        db.session.add(self.doctor)
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def login(self, email, password="password123"):
        return self.client.post(
            "/auth/login",
            data={
                "email": email,
                "password": password,
            },
            follow_redirects=True,
        )

    def test_admin_login_and_dashboard(self):
        response = self.login("admin@test.com")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Administrator Dashboard", response.data)

    def test_patient_cannot_access_admin_dashboard(self):
        self.login("patient@test.com")

        response = self.client.get("/admin/dashboard")

        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_user_cannot_access_admin_dashboard(self):
        response = self.client.get("/admin/dashboard")

        self.assertEqual(response.status_code, 302)

    def test_admin_can_view_doctors(self):
        self.login("admin@test.com")

        response = self.client.get("/admin/doctors")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", response.data)

    def test_admin_can_toggle_doctor_availability(self):
        self.login("admin@test.com")

        response = self.client.post(
            f"/admin/doctors/{self.doctor.doctor_id}/toggle",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)

        updated_doctor = db.session.get(
            Doctor,
            self.doctor.doctor_id,
        )

        self.assertFalse(updated_doctor.is_available)

    def test_admin_can_view_appointments(self):
        appointment = Appointment(
            patient_id=self.patient.user_id,
            doctor_id=self.doctor.doctor_id,
            appointment_date=date.today() + timedelta(days=1),
            appointment_time=time(9, 0),
            status=Appointment.STATUS_BOOKED,
        )

        db.session.add(appointment)
        db.session.commit()

        self.login("admin@test.com")

        response = self.client.get("/admin/appointments")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Patient", response.data)
        self.assertIn(b"Dr. Ahmed Khan", response.data)


if __name__ == "__main__":
    unittest.main()
