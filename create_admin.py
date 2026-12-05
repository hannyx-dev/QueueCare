
from getpass import getpass

from app import create_app
from app.extensions import db
from app.models.user import User

app = create_app()

with app.app_context():
    full_name = input("Enter administrator name: ").strip()
    email = input("Enter administrator email: ").strip().lower()

    if not full_name or not email:
        print("Name and email are required.")
        raise SystemExit

    if User.query.filter_by(email=email).first():
        print("An account with this email already exists.")
        raise SystemExit

    password = getpass("Create administrator password: ")
    confirm_password = getpass("Confirm password: ")

    if len(password) < 8:
        print("Password must be at least 8 characters.")
        raise SystemExit

    if password != confirm_password:
        print("Passwords do not match.")
        raise SystemExit

    admin = User(
        full_name=full_name,
        email=email,
        role="admin",
        is_active=True
    )

    admin.set_password(password)

    db.session.add(admin)
    db.session.commit()

    print("Administrator account created successfully.")
