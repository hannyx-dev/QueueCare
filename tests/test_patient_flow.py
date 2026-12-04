from datetime import date, time, timedelta
import unittest

from flask_login import login_user

from app import create_app
from app.extensions import db
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.user import User


class PatientFlowTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

        self.patient1 = User(
            full_name="Alice Patient",
            email="alice@example.com",
            role="patient",
            contact="03001111111",
        )
        self.patient1.set_password("password123")

        self.patient2 = User(
            full_name="Bob Patient",
            email="bob@example.com",
            role="patient",
            contact="03002222222",
        )
        self.patient2.set_password("password123")

        self.doctor_user = User(
            full_name="Dr. Account",
            email="doctor.user@example.com",
            role="doctor",
        )
        self.doctor_user.set_password("password123")

        self.available_doctor = Doctor(
            full_name="Dr. Ahmed Khan",
            specialization="Cardiology",
            email="ahmed@example.com",
            consultation_fee=2000,
            is_available=True,
        )
        self.unavailable_doctor = Doctor(
            full_name="Dr. Unavailable",
            specialization="Dermatology",
            email="unavailable@example.com",
            consultation_fee=1500,
            is_available=False,
        )

        db.session.add_all(
            [
                self.patient1,
                self.patient2,
                self.doctor_user,
                self.available_doctor,
                self.unavailable_doctor,
            ]
        )
        db.session.commit()

        self.tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.day_after = (date.today() + timedelta(days=2)).isoformat()
        self.yesterday = (date.today() - timedelta(days=1)).isoformat()

        @self.app.route("/_test_login_doctor")
        def _test_login_doctor():
            login_user(self.doctor_user)
            return "ok"

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def login(self, email, password="password123"):
        return self.client.post(
            "/auth/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )

    def test_root_redirect_unauthenticated_and_authenticated(self):
        resp = self.client.get("/", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.location)

        self.login("alice@example.com")
        resp = self.client.get("/", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/patient/dashboard", resp.location)

    def test_registration_login_and_profile_update(self):
        resp = self.client.post(
            "/auth/register",
            data={
                "full_name": "Charlie New",
                "email": "charlie@example.com",
                "contact": "03003333333",
                "password": "password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Registration successful", resp.data)

        login_resp = self.login("charlie@example.com")
        self.assertEqual(login_resp.status_code, 302)
        self.assertIn("/patient/dashboard", login_resp.location)

        profile_resp = self.client.post(
            "/patient/profile",
            data={"full_name": "Charlie Updated", "contact": "03009999999"},
            follow_redirects=True,
        )
        self.assertEqual(profile_resp.status_code, 200)
        self.assertIn(b"Your profile has been updated successfully", profile_resp.data)
        updated = User.query.filter_by(email="charlie@example.com").first()
        self.assertEqual(updated.full_name, "Charlie Updated")
        self.assertEqual(updated.contact, "03009999999")

    def test_non_patient_role_protection(self):
        # Non-patient cannot log in via patient login
        resp = self.login("doctor.user@example.com")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.location)

        # Even if authenticated in session as non-patient, /patient/* returns 403
        self.client.get("/_test_login_doctor")

        for path in [
            "/patient/dashboard",
            "/patient/profile",
            "/patient/doctors",
            "/patient/appointments",
            "/patient/appointments/book",
        ]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 403, f"Expected 403 for {path}")

        # Verify /auth/login does not redirect-loop for authenticated non-patient
        login_get = self.client.get("/auth/login", follow_redirects=False)
        self.assertEqual(login_get.status_code, 200)

    def test_doctor_directory_filter_and_book_link(self):
        self.login("alice@example.com")
        resp = self.client.get("/patient/doctors?specialization=Cardiology")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", resp.data)
        self.assertNotIn(b"Dr. Unavailable", resp.data)
        self.assertIn(b"Book Appointment", resp.data)

    def test_book_appointment_success_and_history(self):
        self.login("alice@example.com")

        # Pre-selecting doctor_id via query string works
        get_book = self.client.get(
            f"/patient/appointments/book?doctor_id={self.available_doctor.doctor_id}"
        )
        self.assertEqual(get_book.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", get_book.data)

        resp = self.client.post(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "09:30",
                "reason": "Routine checkup",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Appointment booked successfully", resp.data)
        self.assertIn(b"Dr. Ahmed Khan", resp.data)
        self.assertIn(b"09:30 AM", resp.data)

        appt = Appointment.query.first()
        self.assertIsNotNone(appt)
        self.assertEqual(appt.patient_id, self.patient1.user_id)
        self.assertEqual(appt.status, Appointment.STATUS_SCHEDULED)

        # Dashboard shows upcoming appointment summary
        dash_resp = self.client.get("/patient/dashboard")
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", dash_resp.data)
        self.assertIn(b"09:30 AM", dash_resp.data)

    def test_reject_past_date_invalid_slot_and_unavailable_doctor(self):
        self.login("alice@example.com")

        # Past date
        resp_past = self.client.post(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.yesterday,
                "appointment_time": "10:00",
            },
        )
        self.assertEqual(resp_past.status_code, 200)
        self.assertIn(b"Appointment date cannot be in the past", resp_past.data)
        self.assertEqual(Appointment.query.count(), 0)

        # Invalid time slot (outside 09:00-16:30 or non-30-min interval)
        for bad_slot in ["08:30", "17:00", "10:15", "not-a-time"]:
            resp_slot = self.client.post(
                "/patient/appointments/book",
                data={
                    "doctor_id": str(self.available_doctor.doctor_id),
                    "appointment_date": self.tomorrow,
                    "appointment_time": bad_slot,
                },
            )
            self.assertEqual(resp_slot.status_code, 200)
            self.assertIn(b"valid 30-minute time slot", resp_slot.data)
        self.assertEqual(Appointment.query.count(), 0)

        # Unavailable doctor
        resp_doc = self.client.post(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.unavailable_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "10:00",
            },
        )
        self.assertEqual(resp_doc.status_code, 200)
        self.assertIn(b"Please select an available doctor", resp_doc.data)
        self.assertEqual(Appointment.query.count(), 0)

    def test_prevent_double_booking_and_allow_rebook_after_cancel(self):
        # Patient 1 books 11:00 AM
        self.login("alice@example.com")
        self.client.post(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "11:00",
            },
        )
        appt = Appointment.query.first()
        self.assertIsNotNone(appt)

        # Patient 2 cannot double-book same doctor, date, time
        self.client.post("/auth/logout")
        self.login("bob@example.com")
        resp_conflict = self.client.post(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "11:00",
            },
        )
        self.assertEqual(resp_conflict.status_code, 200)
        self.assertIn(b"already booked for the selected doctor", resp_conflict.data)
        self.assertEqual(Appointment.query.count(), 1)

        # Patient 1 cancels; Patient 2 can now book the freed slot
        self.client.post("/auth/logout")
        self.login("alice@example.com")
        cancel_resp = self.client.post(
            f"/patient/appointments/{appt.appointment_id}/cancel",
            follow_redirects=True,
        )
        self.assertEqual(cancel_resp.status_code, 200)
        self.assertIn(b"Appointment cancelled successfully", cancel_resp.data)
        db.session.refresh(appt)
        self.assertEqual(appt.status, Appointment.STATUS_CANCELLED)

        self.client.post("/auth/logout")
        self.login("bob@example.com")
        rebook_resp = self.client.post(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "11:00",
            },
            follow_redirects=True,
        )
        self.assertEqual(rebook_resp.status_code, 200)
        self.assertIn(b"Appointment booked successfully", rebook_resp.data)
        self.assertEqual(Appointment.query.count(), 2)

    def test_reschedule_success_and_conflict(self):
        appt1 = Appointment(
            patient_id=self.patient1.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.tomorrow),
            appointment_time=time(9, 0),
            status=Appointment.STATUS_SCHEDULED,
        )
        appt2 = Appointment(
            patient_id=self.patient2.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.day_after),
            appointment_time=time(14, 0),
            status=Appointment.STATUS_SCHEDULED,
        )
        db.session.add_all([appt1, appt2])
        db.session.commit()

        self.login("alice@example.com")

        # Cannot reschedule into Bob's slot
        conflict_resp = self.client.post(
            f"/patient/appointments/{appt1.appointment_id}/reschedule",
            data={
                "appointment_date": self.day_after,
                "appointment_time": "14:00",
            },
        )
        self.assertEqual(conflict_resp.status_code, 200)
        self.assertIn(b"already booked for the selected doctor", conflict_resp.data)

        # Cannot reschedule to a past date
        past_resp = self.client.post(
            f"/patient/appointments/{appt1.appointment_id}/reschedule",
            data={
                "appointment_date": self.yesterday,
                "appointment_time": "15:00",
            },
        )
        self.assertEqual(past_resp.status_code, 200)
        self.assertIn(b"Appointment date cannot be in the past", past_resp.data)

        # Valid reschedule succeeds
        ok_resp = self.client.post(
            f"/patient/appointments/{appt1.appointment_id}/reschedule",
            data={
                "appointment_date": self.day_after,
                "appointment_time": "15:30",
            },
            follow_redirects=True,
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertIn(b"Appointment rescheduled successfully", ok_resp.data)
        db.session.refresh(appt1)
        self.assertEqual(appt1.appointment_date.isoformat(), self.day_after)
        self.assertEqual(appt1.appointment_time, time(15, 30))

    def test_ownership_and_status_guards_on_cancel_and_reschedule(self):
        alice_checked_in = Appointment(
            patient_id=self.patient1.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.tomorrow),
            appointment_time=time(10, 0),
            status=Appointment.STATUS_CHECKED_IN,
        )
        bob_scheduled = Appointment(
            patient_id=self.patient2.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.tomorrow),
            appointment_time=time(10, 30),
            status=Appointment.STATUS_SCHEDULED,
        )
        db.session.add_all([alice_checked_in, bob_scheduled])
        db.session.commit()

        self.login("alice@example.com")

        # Cannot cancel or reschedule checked_in appointment
        r_cancel = self.client.post(
            f"/patient/appointments/{alice_checked_in.appointment_id}/cancel",
            follow_redirects=True,
        )
        self.assertIn(b"Only scheduled appointments can be cancelled", r_cancel.data)

        r_resched = self.client.get(
            f"/patient/appointments/{alice_checked_in.appointment_id}/reschedule",
            follow_redirects=True,
        )
        self.assertIn(b"Only scheduled appointments can be rescheduled", r_resched.data)

        # Cannot cancel or reschedule another patient's appointment
        self.assertEqual(
            self.client.post(
                f"/patient/appointments/{bob_scheduled.appointment_id}/cancel"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/patient/appointments/{bob_scheduled.appointment_id}/reschedule"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/patient/appointments/{bob_scheduled.appointment_id}/reschedule",
                data={"appointment_date": self.day_after, "appointment_time": "16:30"},
            ).status_code,
            403,
        )


if __name__ == "__main__":
    unittest.main()
