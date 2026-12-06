from datetime import date, time

import pytest

from app.doctors import services
from app.errors import ForbiddenError, ServiceError
from app.extensions import db
from app.models import Doctor, User
from tests.conftest import login, make_appt

VALID = {"full_name": "Dr. New", "email": "new@test.com", "password": "Password123",
         "specialization": "ENT", "contact": "0300-1234567"}


# ---- doctor creation / editing -------------------------------------------
def test_create_doctor(app):
    d = services.create_doctor({**VALID, "working_days": ["Mon", "Wed"],
                                "start_time": "09:00", "end_time": "13:00"})
    assert d.doctor_id and d.name == "Dr. New" and d.user.role == "doctor"
    assert d.working_days == "Mon,Wed"
    assert d.user.password != "Password123"  # hashed


@pytest.mark.parametrize("change", [
    {"full_name": ""}, {"email": "not-an-email"}, {"specialization": " "},
    {"password": "short"}, {"contact": "abc"},
])
def test_create_doctor_rejects_invalid_input(app, change):
    with pytest.raises(ServiceError):
        services.create_doctor({**VALID, **change})
    assert db.session.query(Doctor).count() == 0


def test_create_doctor_duplicate_email(app, world):
    with pytest.raises(ServiceError, match="already exists"):
        services.create_doctor({**VALID, "email": "DOC1@test.com"})


def test_update_doctor_and_specialization(app, world):
    services.update_doctor(world.doc1, {"full_name": "Dr. Renamed", "email": "doc1@test.com",
                                        "specialization": "Neurology", "contact": ""})
    d = db.session.get(Doctor, world.doc1.doctor_id)
    assert d.name == "Dr. Renamed" and d.specialization == "Neurology"


def test_update_doctor_email_clash(app, world):
    with pytest.raises(ServiceError):
        services.update_doctor(world.doc1, {"full_name": "X", "email": "doc2@test.com",
                                            "specialization": "Y"})


def test_deactivate_blocks_login_and_reactivate(app, client, world):
    services.set_active(world.doc1, False)
    login(client, "doc1@test.com")
    assert client.get("/doctor/dashboard").status_code == 302  # not logged in
    services.set_active(world.doc1, True)
    login(client, "doc1@test.com")
    assert client.get("/doctor/dashboard").status_code == 200


# ---- availability validation ----------------------------------------------
@pytest.mark.parametrize("days,start,end", [
    ([], "09:00", "13:00"),              # no days
    (["Funday"], "09:00", "13:00"),      # invalid day
    (["Mon"], "13:00", "09:00"),         # end before start
    (["Mon"], "09:00", "09:00"),         # zero length
    (["Mon"], "09:00", "09:15"),         # shorter than one slot
    (["Mon"], "9am", "1pm"),             # bad format
    (["Mon"], "", ""),                   # empty
])
def test_invalid_availability_rejected(app, world, days, start, end):
    with pytest.raises(ServiceError):
        services.update_availability(world.doc1, days, start, end)
    assert world.doc1.start_time == time(9, 0)  # unchanged


def test_update_availability(app, world):
    services.update_availability(world.doc1, ["Fri", "Mon"], "10:00", "12:00")
    assert world.doc1.working_days == "Mon,Fri"
    assert world.doc1.end_time == time(12, 0)


# ---- slots ----------------------------------------------------------------
MONDAY = date(2030, 1, 7)


def test_slots_match_proposal_example(app, world):
    services.update_availability(world.doc1, ["Mon"], "09:00", "13:00")
    slots = services.generate_slots(world.doc1, MONDAY)
    assert [s.strftime("%H:%M") for s in slots] == [
        "09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "12:30"]


def test_no_slots_outside_working_days_or_when_inactive(app, world):
    services.update_availability(world.doc1, ["Mon"], "09:00", "13:00")
    assert services.generate_slots(world.doc1, date(2030, 1, 8)) == []  # Tuesday
    services.set_active(world.doc1, False)
    assert services.generate_slots(world.doc1, MONDAY) == []


def test_available_slots_excludes_booked_but_not_cancelled(app, world):
    services.update_availability(world.doc1, ["Mon"], "09:00", "11:00")
    make_appt(world.doc1, world.p1, MONDAY, time(9, 0), "Booked")
    make_appt(world.doc1, world.p2, MONDAY, time(9, 30), "Cancelled")
    assert [s.strftime("%H:%M") for s in services.available_slots(world.doc1, MONDAY)] \
        == ["09:30", "10:00", "10:30"]


# ---- schedule & consultation status ------------------------------------------
def test_schedule_only_shows_own_appointments_and_filters_by_date(app, world):
    mine = make_appt(world.doc1, world.p1, MONDAY)
    make_appt(world.doc2, world.p2, MONDAY)
    make_appt(world.doc1, world.p3, date(2030, 1, 8))
    assert [a.appointment_id for a in services.get_schedule(world.doc1, MONDAY)] == [mine.appointment_id]


def test_doctor_cannot_modify_another_doctors_appointment(app, world):
    from app.queue import services as q
    appt = make_appt(world.doc2, world.p1)
    q.check_in(appt.appointment_id)
    with pytest.raises(ForbiddenError):
        services.update_consultation_status(world.doc1, appt.appointment_id, "In Progress")


def test_consultation_flow_keeps_queue_in_sync(app, world):
    from app.queue import services as q
    appt = make_appt(world.doc1, world.p1)
    entry = q.check_in(appt.appointment_id)
    with pytest.raises(ServiceError):  # cannot complete before starting
        services.update_consultation_status(world.doc1, appt.appointment_id, "Completed")
    services.update_consultation_status(world.doc1, appt.appointment_id, "In Progress")
    assert (appt.status, entry.status) == ("In Progress", "In Progress")
    services.update_consultation_status(world.doc1, appt.appointment_id, "Completed")
    assert (appt.status, entry.status) == ("Completed", "Completed")


def test_consultation_requires_check_in_and_valid_status(app, world):
    appt = make_appt(world.doc1, world.p1)
    with pytest.raises(ServiceError, match="checked in"):
        services.update_consultation_status(world.doc1, appt.appointment_id, "In Progress")
    with pytest.raises(ServiceError):
        services.update_consultation_status(world.doc1, appt.appointment_id, "Booked")


def test_dashboard_stats(app, world):
    from app.queue import services as q
    a1 = make_appt(world.doc1, world.p1, at=time(9, 0))
    a2 = make_appt(world.doc1, world.p2, at=time(9, 30))
    make_appt(world.doc1, world.p3, at=time(10, 0), status="Cancelled")
    q.check_in(a1.appointment_id); q.check_in(a2.appointment_id)
    services.update_consultation_status(world.doc1, a1.appointment_id, "In Progress")
    s = services.dashboard_stats(world.doc1)
    assert s["scheduled"] == 2 and s["checked_in"] == 1 and s["completed"] == 0
    assert s["current"].appointment_id == a1.appointment_id
    assert s["next_up"].appointment_id == a2.appointment_id


# ---- routes & access control -----------------------------------------------
def test_anonymous_redirected_to_login(client):
    for url in ("/doctors/", "/doctor/dashboard", "/receptionist/dashboard", "/queue/"):
        r = client.get(url)
        assert r.status_code == 302 and "/auth/login" in r.headers["Location"]


def test_role_restrictions(app, client, world):
    login(client, "p1@test.com")
    assert client.get("/doctors/add").status_code == 403
    assert client.get("/doctor/dashboard").status_code == 403
    assert client.get("/queue/").status_code == 403
    client.post("/auth/logout")
    login(client, "doc1@test.com")
    assert client.get("/receptionist/dashboard").status_code == 403
    assert client.get("/doctors/add").status_code == 403
    assert client.post("/receptionist/check-in", data={"appointment_id": 1}).status_code == 403
    client.post("/auth/logout")
    login(client, "rec@test.com")
    assert client.get("/doctors/add").status_code == 403
    assert client.get("/doctor/schedule").status_code == 403


def test_admin_adds_doctor_via_form(app, client, world):
    login(client, "admin@test.com")
    r = client.post("/doctors/add", data={**VALID, "working_days": ["Mon"],
                                          "start_time": "09:00", "end_time": "12:00"})
    assert r.status_code == 302
    assert db.session.query(User).filter_by(email="new@test.com").one().role == "doctor"


def test_admin_form_shows_error_for_invalid_input(app, client, world):
    login(client, "admin@test.com")
    r = client.post("/doctors/add", data={**VALID, "email": "bad"})
    assert r.status_code == 200 and b"valid email" in r.data
    assert db.session.query(User).filter_by(full_name="Dr. New").count() == 0


def test_doctor_updates_own_availability_via_route(app, client, world):
    login(client, "doc1@test.com")
    bad = client.post("/doctor/availability", data={"working_days": ["Mon"],
                                                    "start_time": "14:00", "end_time": "09:00"})
    assert b"later than the start" in bad.data
    ok = client.post("/doctor/availability", data={"working_days": ["Tue"],
                                                   "start_time": "10:00", "end_time": "12:00"})
    assert ok.status_code == 302 and world.doc1.working_days == "Tue"


def test_doctor_cannot_update_other_doctors_appointment_via_route(app, client, world):
    from app.queue import services as q
    appt = make_appt(world.doc2, world.p1)
    q.check_in(appt.appointment_id)
    login(client, "doc1@test.com")
    r = client.post(f"/doctor/appointments/{appt.appointment_id}/status",
                    data={"status": "In Progress"})
    assert r.status_code == 403 and appt.status == "Checked In"


def test_invalid_date_filter_does_not_crash(app, client, world):
    login(client, "doc1@test.com")
    assert client.get("/doctor/schedule?date=garbage").status_code == 200
