from datetime import time

from app import create_app
from app.extensions import db
from app.models.doctor import Doctor
from app.models.user import User

app = create_app()

SAMPLE_DOCTORS = [
    {
        "full_name": "Dr. Ahmed Khan",
        "specialization": "Cardiology",
        "qualification": "MBBS, FCPS Cardiology",
        "experience_years": 12,
        "contact": "03001234567",
        "email": "ahmed.khan@example.com",
        "consultation_fee": 2000,
        "bio": "Experienced cardiologist specializing in heart health.",
    },
    {
        "full_name": "Dr. Sara Ali",
        "specialization": "Dermatology",
        "qualification": "MBBS, FCPS Dermatology",
        "experience_years": 8,
        "contact": "03001234568",
        "email": "sara.ali@example.com",
        "consultation_fee": 1800,
        "bio": "Specialist in skin conditions and dermatological care.",
    },
    {
        "full_name": "Dr. Usman Malik",
        "specialization": "Neurology",
        "qualification": "MBBS, FCPS Neurology",
        "experience_years": 10,
        "contact": "03001234569",
        "email": "usman.malik@example.com",
        "consultation_fee": 2500,
        "bio": "Specializes in neurological disorders and treatment.",
    },
    {
        "full_name": "Dr. Ayesha Noor",
        "specialization": "Pediatrics",
        "qualification": "MBBS, FCPS Pediatrics",
        "experience_years": 6,
        "contact": "03001234570",
        "email": "ayesha.noor@example.com",
        "consultation_fee": 1500,
        "bio": "Provides medical care for infants and children.",
    },
]

with app.app_context():
    added_count = 0

    for item in SAMPLE_DOCTORS:
        existing_user = User.query.filter_by(email=item["email"]).first()
        if existing_user:
            continue

        user = User(
            full_name=item["full_name"],
            email=item["email"],
            role="doctor",
            contact=item["contact"],
            is_active=True,
        )
        user.set_password("Password123")
        db.session.add(user)
        db.session.flush()

        doctor = Doctor(
            user_id=user.user_id,
            specialization=item["specialization"],
            working_days="Mon,Tue,Wed,Thu,Fri",
            start_time=time(9, 0),
            end_time=time(17, 0),
            qualification=item["qualification"],
            experience_years=item["experience_years"],
            consultation_fee=item["consultation_fee"],
            bio=item["bio"],
        )
        db.session.add(doctor)
        added_count += 1

    db.session.commit()
    print(f"{added_count} sample doctors added successfully.")
