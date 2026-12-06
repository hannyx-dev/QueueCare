# Zehra's module: doctor management & clinic queue

## Files owned
app/doctors/ (routes.py, services.py) · app/queue/ (routes.py, services.py)
templates: doctors/, receptionist/, queue/ · tests/test_doctors.py, tests/test_queue.py

## Files added only so the module runs standalone (Hanniya replaces / owns)
app/__init__.py, app/extensions.py, app/models/*, app/auth/routes.py (temporary login),
app/auth/decorators.py (role_required), config/, run.py, seed.py, templates/base.html

## Hooks for Hanniya's booking module
- `app.doctors.services.available_slots(doctor, date)`: bookable 30-min slots (cancelled slots are freed)
- `app.doctors.services.generate_slots(doctor, date)`: all working-hour slots
- `app.doctors.services.list_doctors(active_only=True)`: for the patient doctor directory

## Rules implemented (Integration Contract)
3/4/7 check-in only for a Booked, same-day appointment; once only; cancelled rejected
5/6 queue number created at check-in, sequential per doctor per day (DB unique constraint)
8   doctors only see/modify their own schedule (403 otherwise)
9   queue status changes update the appointment status in the same transaction
    (Skipped keeps the appointment "Checked In", since appointments have no Skipped status)

## Queue transitions
Waiting -> In Progress | Skipped; In Progress -> Completed | Waiting; Skipped -> Waiting; Completed is final.
A doctor can have only one patient In Progress at a time.

## Run
pip install -r requirements.txt
python -m pytest            # 50 tests, SQLite in memory
# MySQL: set DATABASE_URL=mysql+pymysql://user:pass@localhost/queuecare, then python seed.py && python run.py
