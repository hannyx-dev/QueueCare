
from app import create_app
from app.extensions import db
from app.models.doctor import Doctor

app = create_app()

with app.app_context():

    doctors = [
        Doctor(
            full_name="Dr. Ahmed Khan",
            specialization="Cardiology",
            qualification="MBBS, FCPS Cardiology",
            experience_years=12,
            contact="03001234567",
            email="ahmed.khan@example.com",
            consultation_fee=2000,
            bio="Experienced cardiologist specializing in heart health."
        ),
        Doctor(
            full_name="Dr. Sara Ali",
            specialization="Dermatology",
            qualification="MBBS, FCPS Dermatology",
            experience_years=8,
            contact="03001234568",
            email="sara.ali@example.com",
            consultation_fee=1800,
            bio="Specialist in skin conditions and dermatological care."
        ),
        Doctor(
            full_name="Dr. Usman Malik",
            specialization="Neurology",
            qualification="MBBS, FCPS Neurology",
            experience_years=10,
            contact="03001234569",
            email="usman.malik@example.com",
            consultation_fee=2500,
            bio="Specializes in neurological disorders and treatment."
        ),
        Doctor(
            full_name="Dr. Ayesha Noor",
            specialization="Pediatrics",
            qualification="MBBS, FCPS Pediatrics",
            experience_years=6,
            contact="03001234570",
            email="ayesha.noor@example.com",
            consultation_fee=1500,
            bio="Provides medical care for infants and children."
        )
    ]

    added_count = 0

    for doctor in doctors:
        existing_doctor = Doctor.query.filter_by(email=doctor.email).first()

        if not existing_doctor:
            db.session.add(doctor)
            added_count += 1

    db.session.commit()

    print(f"{added_count} sample doctors added successfully.")
