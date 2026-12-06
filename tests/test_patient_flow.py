from datetime import date, time, timedelta
import re
import unittest

from flask_login import login_user

from app import create_app
from app.extensions import db
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.queue import Queue
from app.models.user import User

CSRF_INPUT_RE = re.compile(
    r'<input[^>]*name="csrf_token"[^>]*value="([^"]+)"'
)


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

        self.inactive_patient = User(
            full_name="Inactive Patient",
            email="inactive@example.com",
            role="patient",
            is_active=False,
        )
        self.inactive_patient.set_password("password123")

        self.doctor_user = User(
            full_name="Dr. Account",
            email="doctor.user@example.com",
            role="doctor",
        )
        self.doctor_user.set_password("password123")

        self.avail_doc_user = User(
            full_name="Dr. Ahmed Khan",
            email="ahmed@example.com",
            role="doctor",
            is_active=True,
        )
        self.avail_doc_user.set_password("password123")

        self.second_doc_user = User(
            full_name="Dr. Sara Ali",
            email="sara@example.com",
            role="doctor",
            is_active=True,
        )
        self.second_doc_user.set_password("password123")

        self.unavail_doc_user = User(
            full_name="Dr. Unavailable",
            email="unavailable@example.com",
            role="doctor",
            is_active=False,
        )
        self.unavail_doc_user.set_password("password123")

        db.session.add_all(
            [
                self.patient1,
                self.patient2,
                self.inactive_patient,
                self.doctor_user,
                self.avail_doc_user,
                self.second_doc_user,
                self.unavail_doc_user,
            ]
        )
        db.session.flush()

        self.available_doctor = Doctor(
            user_id=self.avail_doc_user.user_id,
            specialization="Cardiology",
            consultation_fee=2000,
        )
        self.second_available_doctor = Doctor(
            user_id=self.second_doc_user.user_id,
            specialization="Dermatology",
            consultation_fee=1800,
        )
        self.unavailable_doctor = Doctor(
            user_id=self.unavail_doc_user.user_id,
            specialization="Neurology",
            consultation_fee=1500,
        )

        db.session.add_all(
            [
                self.available_doctor,
                self.second_available_doctor,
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

    def get_csrf_token(self, path="/auth/login"):
        resp = self.client.get(path)
        self.assertEqual(resp.status_code, 200, f"Failed GET {path} for CSRF token")
        match = CSRF_INPUT_RE.search(resp.get_data(as_text=True))
        self.assertIsNotNone(match, f"No csrf_token input found on {path}")
        return match.group(1)

    def post_with_csrf(self, path, data=None, token_path=None, follow_redirects=False):
        token = self.get_csrf_token(token_path or path)
        payload = dict(data or {})
        payload["csrf_token"] = token
        return self.client.post(path, data=payload, follow_redirects=follow_redirects)

    def login(self, email, password="password123", follow_redirects=False):
        return self.post_with_csrf(
            "/auth/login",
            data={"email": email, "password": password},
            follow_redirects=follow_redirects,
        )

    def logout(self, follow_redirects=False):
        return self.post_with_csrf(
            "/auth/logout",
            token_path="/patient/dashboard",
            follow_redirects=follow_redirects,
        )

    def test_csrf_protection_rejects_missing_or_invalid_tokens(self):
        # Unauthenticated POSTs without CSRF token must return 400
        self.assertEqual(
            self.client.post(
                "/auth/login",
                data={"email": "alice@example.com", "password": "password123"},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/auth/register",
                data={
                    "full_name": "No Token",
                    "email": "notoken@example.com",
                    "password": "password123",
                },
            ).status_code,
            400,
        )

        # Authenticated POSTs without or with invalid CSRF token must return 400
        self.login("alice@example.com")
        self.assertEqual(
            self.client.post(
                "/patient/profile",
                data={"full_name": "Tampered", "contact": "123"},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/patient/appointments/book",
                data={
                    "csrf_token": "invalid-csrf-token",
                    "doctor_id": str(self.available_doctor.doctor_id),
                    "appointment_date": self.tomorrow,
                    "appointment_time": "09:00",
                },
            ).status_code,
            400,
        )
        self.assertEqual(self.client.post("/auth/logout").status_code, 400)

    def test_root_redirect_unauthenticated_and_authenticated(self):
        resp = self.client.get("/", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.location)

        self.login("alice@example.com")
        resp = self.client.get("/", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/patient/dashboard", resp.location)

    def test_registration_login_logout_and_profile_update(self):
        resp = self.post_with_csrf(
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

        profile_resp = self.post_with_csrf(
            "/patient/profile",
            data={
                "full_name": "Charlie Updated",
                "contact": "03009999999",
                "email": "hacked@example.com",
            },
            follow_redirects=True,
        )
        self.assertEqual(profile_resp.status_code, 200)
        self.assertIn(b"Your profile has been updated successfully", profile_resp.data)
        updated = User.query.filter_by(email="charlie@example.com").first()
        self.assertIsNotNone(updated)
        self.assertEqual(updated.full_name, "Charlie Updated")
        self.assertEqual(updated.contact, "03009999999")

        # GET logout is rejected (POST only)
        self.assertEqual(self.client.get("/auth/logout").status_code, 405)

        # POST logout clears session and prevents subsequent dashboard access
        logout_resp = self.logout(follow_redirects=True)
        self.assertEqual(logout_resp.status_code, 200)
        self.assertIn(b"You have been logged out", logout_resp.data)

        after_logout = self.client.get("/patient/dashboard", follow_redirects=False)
        self.assertEqual(after_logout.status_code, 302)
        self.assertIn("/auth/login", after_logout.location)

    def test_registration_validation_errors(self):
        cases = [
            (
                {"full_name": "", "email": "x@example.com", "password": "password123"},
                b"Please complete all required fields",
            ),
            (
                {
                    "full_name": "A" * 101,
                    "email": "x@example.com",
                    "password": "password123",
                },
                b"Full name cannot exceed 100 characters",
            ),
            (
                {
                    "full_name": "Valid Name",
                    "email": ("a" * 110) + "@example.com",
                    "password": "password123",
                },
                b"Email address cannot exceed 120 characters",
            ),
            (
                {
                    "full_name": "Valid Name",
                    "email": "not-an-email",
                    "password": "password123",
                },
                b"Please enter a valid email address",
            ),
            (
                {
                    "full_name": "Valid Name",
                    "email": "x@example.com",
                    "contact": "1" * 21,
                    "password": "password123",
                },
                b"Contact number cannot exceed 20 characters",
            ),
            (
                {"full_name": "Valid Name", "email": "x@example.com", "password": "short"},
                b"Password must be at least 8 characters long",
            ),
            (
                {
                    "full_name": "Alice Duplicate",
                    "email": "alice@example.com",
                    "password": "password123",
                },
                b"An account with this email already exists",
            ),
        ]

        initial_count = User.query.count()
        for form_data, expected_msg in cases:
            resp = self.post_with_csrf(
                "/auth/register", data=form_data, follow_redirects=True
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn(expected_msg, resp.data)
        self.assertEqual(User.query.count(), initial_count)

    def test_invalid_login_cases(self):
        # Wrong password
        bad_pw = self.login("alice@example.com", "wrongpass", follow_redirects=True)
        self.assertEqual(bad_pw.status_code, 200)
        self.assertIn(b"Invalid email or password", bad_pw.data)

        # Unknown email
        unknown = self.login("nobody@example.com", "password123", follow_redirects=True)
        self.assertEqual(unknown.status_code, 200)
        self.assertIn(b"Invalid email or password", unknown.data)

        # Inactive patient account
        inactive = self.login("inactive@example.com", "password123", follow_redirects=True)
        self.assertEqual(inactive.status_code, 200)
        self.assertIn(b"Invalid email or password", inactive.data)

        # Confirm still unauthenticated
        self.assertEqual(
            self.client.get("/patient/dashboard", follow_redirects=False).status_code,
            302,
        )

    def test_profile_validation_errors(self):
        self.login("alice@example.com")

        empty_name = self.post_with_csrf(
            "/patient/profile",
            data={"full_name": "   ", "contact": "03001111111"},
            follow_redirects=True,
        )
        self.assertIn(b"Full name is required", empty_name.data)

        long_name = self.post_with_csrf(
            "/patient/profile",
            data={"full_name": "A" * 101, "contact": "03001111111"},
            follow_redirects=True,
        )
        self.assertIn(b"Full name cannot exceed 100 characters", long_name.data)

        long_contact = self.post_with_csrf(
            "/patient/profile",
            data={"full_name": "Alice Patient", "contact": "9" * 21},
            follow_redirects=True,
        )
        self.assertIn(b"Contact number cannot exceed 20 characters", long_contact.data)

        db.session.refresh(self.patient1)
        self.assertEqual(self.patient1.full_name, "Alice Patient")
        self.assertEqual(self.patient1.contact, "03001111111")

    def test_non_patient_role_protection(self):
        # Doctor logs in and is redirected to doctor dashboard
        resp = self.login("doctor.user@example.com")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/doctor/dashboard", resp.location)

        # Authenticated doctor cannot access /patient/* (returns 403)
        for path in [
            "/patient/dashboard",
            "/patient/profile",
            "/patient/doctors",
            "/patient/appointments",
            "/patient/appointments/book",
        ]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 403, f"Expected 403 for {path}")

        # Verify /auth/login redirects authenticated doctor to their dashboard (no loop)
        login_get = self.client.get("/auth/login", follow_redirects=False)
        self.assertEqual(login_get.status_code, 302)
        self.assertIn("/doctor/dashboard", login_get.location)

    def test_doctor_directory_filter_empty_and_book_link(self):
        # Unauthenticated redirects to login
        unauth = self.client.get("/patient/doctors", follow_redirects=False)
        self.assertEqual(unauth.status_code, 302)

        self.login("alice@example.com")

        # Unfiltered lists all available doctors only
        all_resp = self.client.get("/patient/doctors")
        self.assertEqual(all_resp.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", all_resp.data)
        self.assertIn(b"Dr. Sara Ali", all_resp.data)
        self.assertNotIn(b"Dr. Unavailable", all_resp.data)

        # Filtered match
        resp = self.client.get("/patient/doctors?specialization=Cardiology")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", resp.data)
        self.assertNotIn(b"Dr. Sara Ali", resp.data)
        self.assertIn(b"Book Appointment", resp.data)

        # Empty match
        empty_resp = self.client.get("/patient/doctors?specialization=Orthopedics")
        self.assertEqual(empty_resp.status_code, 200)
        self.assertIn(b"No doctors are currently available", empty_resp.data)

    def test_book_appointment_success_and_history_partitioning(self):
        # Seed historical and active appointments for Alice
        checked_in = Appointment(
            patient_id=self.patient1.user_id,
            doctor_id=self.second_available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.day_after),
            appointment_time=time(11, 0),
            status=Appointment.STATUS_CHECKED_IN,
        )
        completed = Appointment(
            patient_id=self.patient1.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.yesterday),
            appointment_time=time(10, 0),
            status=Appointment.STATUS_COMPLETED,
        )
        db.session.add_all([checked_in, completed])
        db.session.flush()
        db.session.add_all([
            Queue(
                appointment_id=checked_in.appointment_id,
                doctor_id=checked_in.doctor_id,
                queue_number=3,
                queue_date=checked_in.appointment_date,
                status="Waiting",
            ),
            Queue(
                appointment_id=completed.appointment_id,
                doctor_id=completed.doctor_id,
                queue_number=1,
                queue_date=completed.appointment_date,
                status="Completed",
            ),
        ])
        db.session.commit()

        self.login("alice@example.com")

        # Pre-selecting doctor_id via query string works
        get_book = self.client.get(
            f"/patient/appointments/book?doctor_id={self.available_doctor.doctor_id}"
        )
        self.assertEqual(get_book.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", get_book.data)

        resp = self.post_with_csrf(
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
        self.assertIn(b"Queue #:</strong> 3", resp.data)
        self.assertIn(b"completed", resp.data)

        # Dashboard shows upcoming appointment summary
        dash_resp = self.client.get("/patient/dashboard")
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn(b"Dr. Ahmed Khan", dash_resp.data)
        self.assertIn(b"09:30 AM", dash_resp.data)

    def test_booking_validation_past_date_invalid_slot_reason_and_doctor(self):
        self.login("alice@example.com")

        # Non-numeric / missing doctor
        resp_bad_doc = self.post_with_csrf(
            "/patient/appointments/book",
            data={
                "doctor_id": "abc",
                "appointment_date": self.tomorrow,
                "appointment_time": "10:00",
            },
        )
        self.assertEqual(resp_bad_doc.status_code, 200)
        self.assertIn(b"Please select an available doctor", resp_bad_doc.data)

        # Unavailable doctor
        resp_unavail = self.post_with_csrf(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.unavailable_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "10:00",
            },
        )
        self.assertEqual(resp_unavail.status_code, 200)
        self.assertIn(b"Please select an available doctor", resp_unavail.data)

        # Past date
        resp_past = self.post_with_csrf(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.yesterday,
                "appointment_time": "10:00",
            },
        )
        self.assertEqual(resp_past.status_code, 200)
        self.assertIn(b"Appointment date cannot be in the past", resp_past.data)

        # Invalid time slot
        for bad_slot in ["08:30", "17:00", "10:15", "not-a-time"]:
            resp_slot = self.post_with_csrf(
                "/patient/appointments/book",
                data={
                    "doctor_id": str(self.available_doctor.doctor_id),
                    "appointment_date": self.tomorrow,
                    "appointment_time": bad_slot,
                },
            )
            self.assertEqual(resp_slot.status_code, 200)
            self.assertIn(b"valid 30-minute time slot", resp_slot.data)

        # Reason > 255 characters
        resp_reason = self.post_with_csrf(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "10:00",
                "reason": "R" * 256,
            },
        )
        self.assertEqual(resp_reason.status_code, 200)
        self.assertIn(b"Reason for visit cannot exceed 255 characters", resp_reason.data)
        self.assertEqual(Appointment.query.count(), 0)

    def test_prevent_doctor_and_patient_double_booking_and_rebook_after_cancel(self):
        # Patient 1 books Dr. Ahmed at 11:00 AM
        self.login("alice@example.com")
        self.post_with_csrf(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.available_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "11:00",
            },
        )
        appt = Appointment.query.first()
        self.assertIsNotNone(appt)

        # Patient 1 cannot also book Dr. Sara at the exact same date & time (self-conflict)
        self_conflict = self.post_with_csrf(
            "/patient/appointments/book",
            data={
                "doctor_id": str(self.second_available_doctor.doctor_id),
                "appointment_date": self.tomorrow,
                "appointment_time": "11:00",
            },
        )
        self.assertEqual(self_conflict.status_code, 200)
        self.assertIn(
            b"already have an appointment scheduled at this date and time",
            self_conflict.data,
        )
        self.assertEqual(Appointment.query.count(), 1)

        # Patient 2 cannot double-book Dr. Ahmed at 11:00 AM
        self.logout()
        self.login("bob@example.com")
        resp_conflict = self.post_with_csrf(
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
        self.logout()
        self.login("alice@example.com")
        cancel_resp = self.post_with_csrf(
            f"/patient/appointments/{appt.appointment_id}/cancel",
            token_path="/patient/appointments",
            follow_redirects=True,
        )
        self.assertEqual(cancel_resp.status_code, 200)
        self.assertIn(b"Appointment cancelled successfully", cancel_resp.data)
        db.session.refresh(appt)
        self.assertEqual(appt.status, Appointment.STATUS_CANCELLED)

        self.logout()
        self.login("bob@example.com")
        rebook_resp = self.post_with_csrf(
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

    def test_reschedule_success_self_conflict_and_doctor_conflict(self):
        appt1 = Appointment(
            patient_id=self.patient1.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.tomorrow),
            appointment_time=time(9, 0),
            status=Appointment.STATUS_SCHEDULED,
        )
        alice_other = Appointment(
            patient_id=self.patient1.user_id,
            doctor_id=self.second_available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.day_after),
            appointment_time=time(13, 0),
            status=Appointment.STATUS_SCHEDULED,
        )
        bob_appt = Appointment(
            patient_id=self.patient2.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.day_after),
            appointment_time=time(14, 0),
            status=Appointment.STATUS_SCHEDULED,
        )
        db.session.add_all([appt1, alice_other, bob_appt])
        db.session.commit()

        self.login("alice@example.com")

        # Cannot reschedule into Bob's doctor slot
        conflict_resp = self.post_with_csrf(
            f"/patient/appointments/{appt1.appointment_id}/reschedule",
            data={
                "appointment_date": self.day_after,
                "appointment_time": "14:00",
            },
        )
        self.assertEqual(conflict_resp.status_code, 200)
        self.assertIn(b"already booked for the selected doctor", conflict_resp.data)

        # Cannot reschedule into Alice's own existing slot with another doctor
        self_conflict = self.post_with_csrf(
            f"/patient/appointments/{appt1.appointment_id}/reschedule",
            data={
                "appointment_date": self.day_after,
                "appointment_time": "13:00",
            },
        )
        self.assertEqual(self_conflict.status_code, 200)
        self.assertIn(
            b"already have another appointment scheduled at this date and time",
            self_conflict.data,
        )

        # Cannot reschedule to a past date
        past_resp = self.post_with_csrf(
            f"/patient/appointments/{appt1.appointment_id}/reschedule",
            data={
                "appointment_date": self.yesterday,
                "appointment_time": "15:00",
            },
        )
        self.assertEqual(past_resp.status_code, 200)
        self.assertIn(b"Appointment date cannot be in the past", past_resp.data)

        # Valid reschedule succeeds (even if keeping same slot excludes self cleanly)
        ok_resp = self.post_with_csrf(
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

    def test_ownership_missing_ids_and_all_status_restrictions(self):
        non_modifiable = []
        for idx, status in enumerate(
            [
                Appointment.STATUS_CHECKED_IN,
                Appointment.STATUS_IN_PROGRESS,
                Appointment.STATUS_COMPLETED,
                Appointment.STATUS_CANCELLED,
            ]
        ):
            non_modifiable.append(
                Appointment(
                    patient_id=self.patient1.user_id,
                    doctor_id=self.available_doctor.doctor_id,
                    appointment_date=date.fromisoformat(self.tomorrow),
                    appointment_time=time(9 + idx, 0),
                    status=status,
                )
            )
        bob_scheduled = Appointment(
            patient_id=self.patient2.user_id,
            doctor_id=self.available_doctor.doctor_id,
            appointment_date=date.fromisoformat(self.tomorrow),
            appointment_time=time(16, 0),
            status=Appointment.STATUS_SCHEDULED,
        )
        db.session.add_all(non_modifiable + [bob_scheduled])
        db.session.commit()

        self.login("alice@example.com")

        # GET cancel is not allowed
        self.assertEqual(
            self.client.get(
                f"/patient/appointments/{non_modifiable[0].appointment_id}/cancel"
            ).status_code,
            405,
        )

        # Missing appointment IDs return 404
        self.assertEqual(
            self.post_with_csrf(
                "/patient/appointments/99999/cancel",
                token_path="/patient/dashboard",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get("/patient/appointments/99999/reschedule").status_code,
            404,
        )
        self.assertEqual(
            self.post_with_csrf(
                "/patient/appointments/99999/reschedule",
                data={"appointment_date": self.day_after, "appointment_time": "16:30"},
                token_path="/patient/dashboard",
            ).status_code,
            404,
        )

        # All non-scheduled statuses cannot be cancelled or rescheduled
        for appt in non_modifiable:
            r_cancel = self.post_with_csrf(
                f"/patient/appointments/{appt.appointment_id}/cancel",
                token_path="/patient/dashboard",
                follow_redirects=True,
            )
            self.assertIn(b"Only scheduled appointments can be cancelled", r_cancel.data)

            r_resched_get = self.client.get(
                f"/patient/appointments/{appt.appointment_id}/reschedule",
                follow_redirects=True,
            )
            self.assertIn(
                b"Only scheduled appointments can be rescheduled", r_resched_get.data
            )

            r_resched_post = self.post_with_csrf(
                f"/patient/appointments/{appt.appointment_id}/reschedule",
                data={"appointment_date": self.day_after, "appointment_time": "16:30"},
                token_path="/patient/dashboard",
                follow_redirects=True,
            )
            self.assertIn(
                b"Only scheduled appointments can be rescheduled", r_resched_post.data
            )

        # Cannot cancel or reschedule another patient's appointment
        self.assertEqual(
            self.post_with_csrf(
                f"/patient/appointments/{bob_scheduled.appointment_id}/cancel",
                token_path="/patient/dashboard",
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
            self.post_with_csrf(
                f"/patient/appointments/{bob_scheduled.appointment_id}/reschedule",
                data={"appointment_date": self.day_after, "appointment_time": "16:30"},
                token_path="/patient/dashboard",
            ).status_code,
            403,
        )


if __name__ == "__main__":
    unittest.main()
