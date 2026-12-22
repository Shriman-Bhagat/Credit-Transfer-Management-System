"""Create 300 distinct synthetic users in local demo database, never production."""
from sqlalchemy import select
from app.database import SessionLocal
from app.models import User, UserRole
from app.security import hash_password
from app.config import settings

if __name__ == "__main__":
    if not settings.demo_mode:
        raise SystemExit("Load fixtures forbidden outside demo mode")
    with SessionLocal() as db:
        existing=set(db.scalars(select(User.email).where(User.email.like("load-%@ctms.example.com"))))
        for i in range(1,301):
            email=f"load-{i:03}@ctms.example.com"
            if email not in existing:
                db.add(User(name=f"Load Student {i:03}",email=email,password_hash=hash_password("LoadOnly123!"),role=UserRole.STUDENT,department="CSE",is_active=True))
        db.commit()
    print("300 synthetic student accounts available")
