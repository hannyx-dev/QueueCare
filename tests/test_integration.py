"""End-to-end system-level integration tests (Section 10 of Guidelines)."""

from datetime import date, time

from app.extensions import db
from app.models import Appointment, Queue
from app.models.constants import BOOKED, CHECKED_IN, COMPLETED, IN_PROGRESS
from tests.conftest import PASSWORD, login, make_doctor, make_user


def test_end_to_end_patient_receptionist_doctor_flow(app, client):
    """Verify the 10-step end-to-end workflow across all modules."""
    doc = make_doctor("e2e_doc@test.com", "Dr. E2E", "Cardiology")
    make_user("receptionist", "e2e_rec@test.com", "Rita Reception")

    # 1. Patient registers and logs in
    reg = client.post(
        "/auth/register",
        data={
            "full_name": "E2E Patient",
            "email": "e2e_pat@test.com",
            "password": PASSWORD,
            "contact": "03001234567",
        },
    )
    assert reg.status_code == 302
    assert "/auth/login" in reg.headers["Location"]

    log = login(client, "e2e_pat@test.com", PASSWORD)
    assert log.status_code == 302
    assert "/patient/dashboard" in log.headers["Location"]

    # 2. Patient views available doctors
    docs_page = client.get("/patient/doctors")
    assert docs_page.status_code == 200
    assert b"Dr. E2E" in docs_page.data

    # 3. Patient books an appointment (valid slot within doctor's 09:00-13:00 hours)
    today_str = date.today().isoformat()
    bad_slot = client.post(
        "/patient/appointments/book",
        data={
            "doctor_id": str(doc.doctor_id),
            "appointment_date": today_str,
            "appointment_time": "16:00",  # outside 09:00-13:00
        },
    )
    assert bad_slot.status_code == 200
    assert b"outside the doctor" in bad_slot.data

    book = client.post(
        "/patient/appointments/book",
        data={
            "doctor_id": str(doc.doctor_id),
            "appointment_date": today_str,
            "appointment_time": "09:30",
            "reason": "Routine checkup",
        },
    )
    assert book.status_code == 302
    appt = db.session.query(Appointment).filter_by(doctor_id=doc.doctor_id).first()
    assert appt is not None
    assert appt.status == BOOKED
    client.post("/auth/logout")

    # 4 & 5 & 6. Receptionist views appointment, checks in patient, queue number generated
    login(client, "e2e_rec@test.com", PASSWORD)
    rec_dash = client.get("/receptionist/dashboard?q=E2E")
    assert rec_dash.status_code == 200
    assert b"E2E Patient" in rec_dash.data

    checkin = client.post(
        "/receptionist/check-in",
        data={"appointment_id": str(appt.appointment_id)},
    )
    assert checkin.status_code == 302
    db.session.refresh(appt)
    assert appt.status == CHECKED_IN
    assert appt.queue_number == 1
    entry = db.session.query(Queue).filter_by(appointment_id=appt.appointment_id).first()
    assert entry is not None
    assert entry.queue_number == 1
    client.post("/auth/logout")

    # 7 & 8 & 9. Doctor views schedule, starts consultation, completes consultation
    login(client, "e2e_doc@test.com", PASSWORD)
    sched = client.get(f"/doctor/schedule?date={today_str}")
    assert sched.status_code == 200
    assert b"E2E Patient" in sched.data

    start = client.post(
        f"/doctor/appointments/{appt.appointment_id}/status",
        data={"status": IN_PROGRESS, "date": today_str},
    )
    assert start.status_code == 302
    db.session.refresh(appt)
    db.session.refresh(entry)
    assert appt.status == IN_PROGRESS
    assert entry.status == IN_PROGRESS

    complete = client.post(
        f"/doctor/appointments/{appt.appointment_id}/status",
        data={"status": COMPLETED, "date": today_str},
    )
    assert complete.status_code == 302

    # 10. Queue reflects Completed status
    db.session.refresh(appt)
    db.session.refresh(entry)
    assert appt.status == COMPLETED
    assert entry.status == COMPLETED
    q_board = client.get(f"/queue/?date={today_str}")
    assert q_board.status_code == 200
    assert b"Completed" in q_board.data
