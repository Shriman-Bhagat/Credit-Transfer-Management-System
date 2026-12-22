import getpass
from sqlalchemy import select
from app.database import SessionLocal
from app.models import User, UserRole
from app.security import hash_password

if __name__ == "__main__":
    email=input("Administrator email: ").strip().lower()
    name=input("Name: ").strip()
    password=getpass.getpass("Password (minimum 12 characters): ")
    if not email or "@" not in email or not name or len(password)<12 or len(password)>128:
        raise SystemExit("Invalid account details")
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email==email)):
            raise SystemExit("Account already exists; refusing to overwrite")
        db.add(User(email=email,name=name,role=UserRole.ADMIN,department="IT",password_hash=hash_password(password)))
        db.commit()
    print("Administrator created")
