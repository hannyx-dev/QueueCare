"""Shared status values from the Integration Contract (section 6). Do not rename."""

BOOKED = "Booked"
CANCELLED = "Cancelled"
CHECKED_IN = "Checked In"
IN_PROGRESS = "In Progress"
COMPLETED = "Completed"
APPOINTMENT_STATUSES = [BOOKED, CANCELLED, CHECKED_IN, IN_PROGRESS, COMPLETED]

WAITING = "Waiting"
SKIPPED = "Skipped"
QUEUE_STATUSES = [WAITING, IN_PROGRESS, COMPLETED, SKIPPED]

ROLES = ["patient", "doctor", "receptionist", "admin"]
