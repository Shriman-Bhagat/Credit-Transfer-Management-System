import uuid
from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.models import User, AuthSession

password_hash = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)

def oauth2_scheme(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> str:
    if not credentials:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate":"Bearer"})
    return credentials.credentials

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except Exception:
        return False

def create_access_token(user_id: uuid.UUID, db: Session) -> str:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_minutes)
    session = AuthSession(user_id=user_id, expires_at=expires)
    db.add(session)
    db.flush()
    token = jwt.encode({"sub": str(user_id), "jti": str(session.id), "iat": now, "exp": expires}, settings.secret_key, algorithm="HS256")
    db.commit()
    return token

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    unauthorized = HTTPException(status_code=401, detail="Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["jti"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise unauthorized
    session = db.get(AuthSession, session_id)
    if not session or session.user_id != user_id or session.expires_at <= datetime.now(timezone.utc):
        raise unauthorized
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise unauthorized
    return user
