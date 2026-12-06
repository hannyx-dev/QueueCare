from datetime import date, time, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.errors import ServiceError
from app.extensions import db
from app.models import Queue
from app.queue import services
from tests.conftest import login, make_appt


# ---- check-in ----------------------------------------------------------------
def test_check_in_valid_appointment(app, world):
    appt = make_appt(world.doc1, world.p1)
    entry = services.check_in(appt.appointment_id)
    assert entry.queue_number == 1 and entry.display_number == "001"
    assert entry.status == "Waiting" and appt.status == "Checked In"


def test_queue_numbers_are_sequential_per_doctor(app, world):
    ids = [make_appt(world.doc1, p, at=time(9 + i // 2, (i % 2) * 30)).appointment_id
           for i, p in enumerate([world.p1, world.p2, world.p3])]
    other = make_appt(world.doc2, world.p1, at=time(9, 0))
    assert [services.check_in(i).queue_number for i in ids] == [1, 2, 3]
    assert services.check_in(other.appointment_id).queue_number == 1  # separate sequence


def test_queue_numbers_reset_each_day(app, world):
    tomorrow = date.today() + timedelta(days=1)
    a_today = make_appt(world.doc1, world.p1)
    a_tomorrow = make_appt(world.doc1, world.p2, on_date=tomorrow)
    assert services.check_in(a_today.appointment_id).queue_number == 1
    assert services.check_in(a_tomorrow.appointment_id, on_date=tomorrow).queue_number == 1


def test_duplicate_check_in_prevented(app, world):
    appt = make_appt(world.doc1, world.p1)
    services.check_in(appt.appointment_id)
    with pytest.raises(ServiceError, match="already been checked in"):
        services.check_in(appt.appointment_id)
    assert db.session.query(Queue).count() == 1


def test_cancelled_appointment_cannot_check_in(app, world):
    appt = make_appt(world.doc1, world.p1, status="Cancelled")
    with pytest.raises(ServiceError, match="Cancelled"):
        services.check_in(appt.appointment_id)
    assert db.session.query(Queue).count() == 0


def test_check_in_rejects_wrong_day_and_missing_appointment(app, world):
    future = make_appt(world.doc1, world.p1, on_date=date.today() + timedelta(days=3))
    with pytest.raises(ServiceError, match="today"):
        services.check_in(future.appointment_id)
    with pytest.raises(ServiceError, match="not found"):
        services.check_in(9999)


def test_database_error_during_check_in_is_handled(app, world, monkeypatch):
    appt = make_appt(world.doc1, world.p1)

    def boom():
        raise OperationalError("COMMIT", {}, Exception("connection lost"))
    monkeypatch.setattr(db.session, "commit", boom)
    with pytest.raises(ServiceError, match="database error"):
        services.check_in(appt.appointment_id)
    monkeypatch.undo()
    db.session.expire_all()
    assert appt.status == "Booked" and db.session.query(Queue).count() == 0


def test_queue_unique_constraint_enforced(app, world):
    a1 = make_appt(world.doc1, world.p1, at=time(9, 0))
    a2 = make_appt(world.doc1, world.p2, at=time(9, 30))
    db.session.add(Queue(appointment_id=a1.appointment_id, doctor_id=world.doc1.doctor_id,
                         queue_number=1, queue_date=date.today()))
    db.session.commit()
    db.session.add(Queue(appointment_id=a2.appointment_id, doctor_id=world.doc1.doctor_id,
                         queue_number=1, queue_date=date.today()))
    with pytest.raises(Exception):
        db.session.commit()
    db.session.rollback()


# ---- status updates ----------------------------------------------------------
def _checked_in(world, n=2):
    entries = []
    for i, p in enumerate([world.p1, world.p2, world.p3][:n]):
        a = make_appt(world.doc1, p, at=time(9 + i // 2, (i % 2) * 30))
        entries.append(services.check_in(a.appointment_id))
    return entries


def test_status_updates_sync_appointment_status(app, world):
    (e1, _) = _checked_in(world)
    services.update_queue_status(e1.queue_id, "In Progress")
    assert (e1.status, e1.appointment.status) == ("In Progress", "In Progress")
    services.update_queue_status(e1.queue_id, "Completed")
    assert (e1.status, e1.appointment.status) == ("Completed", "Completed")


def test_skip_and_recall(app, world):
    (e1, _) = _checked_in(world)
    services.update_queue_status(e1.queue_id, "Skipped")
    assert e1.status == "Skipped" and e1.appointment.status == "Checked In"
    services.update_queue_status(e1.queue_id, "Waiting")
    assert e1.status == "Waiting"


def test_invalid_transitions_and_statuses_rejected(app, world):
    (e1, _) = _checked_in(world)
    with pytest.raises(ServiceError):
        services.update_queue_status(e1.queue_id, "Completed")  # Waiting -> Completed
    with pytest.raises(ServiceError):
        services.update_queue_status(e1.queue_id, "Banana")
    with pytest.raises(ServiceError):
        services.update_queue_status(e1.queue_id, "Waiting")  # no change
    with pytest.raises(ServiceError):
        services.update_queue_status(9999, "In Progress")
    services.update_queue_status(e1.queue_id, "In Progress")
    services.update_queue_status(e1.queue_id, "Completed")
    with pytest.raises(ServiceError):
        services.update_queue_status(e1.queue_id, "Waiting")  # completed is final


def test_only_one_patient_in_progress_per_doctor(app, world):
    (e1, e2) = _checked_in(world)
    services.update_queue_status(e1.queue_id, "In Progress")
    with pytest.raises(ServiceError, match="already seeing"):
        services.update_queue_status(e2.queue_id, "In Progress")
    assert e2.status == "Waiting" and e2.appointment.status == "Checked In"


# ---- queue board / search ------------------------------------------------------
def test_board_shows_serving_and_next(app, world):
    e1, e2, e3 = _checked_in(world, 3)
    services.update_queue_status(e1.queue_id, "In Progress")
    services.update_queue_status(e1.queue_id, "Completed")
    services.update_queue_status(e2.queue_id, "In Progress")
    (block,) = services.build_queue_board()
    assert block["serving"].queue_id == e2.queue_id
    assert block["next"].queue_id == e3.queue_id
    assert [x.queue_number for x in block["entries"]] == [1, 2, 3]


def test_search_by_patient_doctor_and_id(app, world):
    a1 = make_appt(world.doc1, world.p1)
    make_appt(world.doc2, world.p2)
    assert [a.appointment_id for a in services.search_appointments("patient a")] == [a1.appointment_id]
    assert len(services.search_appointments("dr. two")) == 1
    assert [a.appointment_id for a in services.search_appointments(str(a1.appointment_id))] == [a1.appointment_id]
    assert len(services.search_appointments("")) == 2
    assert services.search_appointments("nobody") == []


# ---- routes -----------------------------------------------------------------------
def test_receptionist_check_in_and_queue_update_via_routes(app, client, world):
    appt = make_appt(world.doc1, world.p1)
    login(client, "rec@test.com")
    assert b"Patient A" in client.get("/receptionist/dashboard").data
    r = client.post("/receptionist/check-in", data={"appointment_id": appt.appointment_id},
                    follow_redirects=True)
    assert b"Queue number 001" in r.data
    again = client.post("/receptionist/check-in", data={"appointment_id": appt.appointment_id},
                        follow_redirects=True)
    assert b"already been checked in" in again.data
    entry = db.session.query(Queue).one()
    client.post(f"/queue/update/{entry.queue_id}", data={"status": "In Progress"})
    assert entry.status == "In Progress"
    assert b"Now serving" in client.get("/queue/").data


def test_check_in_route_handles_garbage_input(app, client, world):
    login(client, "rec@test.com")
    r = client.post("/receptionist/check-in", data={"appointment_id": "abc"}, follow_redirects=True)
    assert r.status_code == 200 and b"valid appointment" in r.data


def test_doctor_sees_only_own_queue_and_cannot_update_it(app, client, world):
    a1 = make_appt(world.doc1, world.p1)
    a2 = make_appt(world.doc2, world.p2)
    e1, e2 = services.check_in(a1.appointment_id), services.check_in(a2.appointment_id)
    login(client, "doc1@test.com")
    page = client.get("/queue/").data
    assert b"Patient A" in page and b"Patient B" not in page
    assert client.post(f"/queue/update/{e1.queue_id}", data={"status": "In Progress"}).status_code == 403
