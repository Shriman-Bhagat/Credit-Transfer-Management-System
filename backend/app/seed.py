from sqlalchemy import select
from app.database import Base, engine, SessionLocal
from app.models import User, UserRole, LNMIITCourse
from app.security import hash_password

USERS = [
 ("Demo Student","student@ctms.example.com","Student123!",UserRole.STUDENT,"CSE"),
 ("Demo Coordinator","coordinator@ctms.example.com","Coordinator123!",UserRole.COORDINATOR,"CSE"),
 ("Demo Dean","dean@ctms.example.com","Dean123!",UserRole.HOD_DEAN,"Academics"),
 ("Demo Academic Office","office@ctms.example.com","Office123!",UserRole.ACADEMIC_OFFICE,"Academics"),
 ("Demo Administrator","admin@ctms.example.com","Admin123!",UserRole.ADMIN,"IT"),
]
COURSES = [
 ("CSE231","Data Structures and Algorithms",4,"CSE"),
 ("CSE232","Database Management Systems",4,"CSE"),
 ("CSE233","Operating Systems",4,"CSE"),
 ("ECE201","Digital Logic Design",3,"ECE"),
 ("MTH201","Probability and Statistics",4,"Mathematics"),
]
def main():
    from app.config import settings
    if not settings.demo_mode:
        raise RuntimeError("Demo seeding disabled outside demo mode")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        for name,email,password,role,department in USERS:
            if not db.scalar(select(User).where(User.email == email)):
                db.add(User(name=name,email=email,password_hash=hash_password(password),role=role,department=department,is_active=True))
                print(f"Seeded {email}")
            else: print(f"Already exists: {email}")
        for code,title,credits,department in COURSES:
            if not db.scalar(select(LNMIITCourse).where(LNMIITCourse.code==code)):
                db.add(LNMIITCourse(code=code,title=title,credits=credits,department=department,is_active=True))
        db.commit()
if __name__ == "__main__": main()
