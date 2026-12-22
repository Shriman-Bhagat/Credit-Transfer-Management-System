from datetime import datetime, timezone
from sqlalchemy import delete
from app.database import SessionLocal
from app.models import AuthSession

if __name__ == "__main__":
    with SessionLocal() as db:
        result=db.execute(delete(AuthSession).where(AuthSession.expires_at<=datetime.now(timezone.utc)))
        db.commit()
        print(f"Expired sessions purged: {result.rowcount}")
