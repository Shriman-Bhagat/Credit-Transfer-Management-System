
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserRole, AuthSession
from app.config import settings
import uuid, jwt
from datetime import datetime, timezone
from threading import BoundedSemaphore
from fastapi import Response

login_slots = BoundedSemaphore(4)
from app.security import oauth2_scheme
from app.schemas import LoginInput, RegisterInput, TokenOut, UserOut
from app.security import (
    create_access_token,
    verify_password,
    hash_password,
    get_current_user,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterInput, db: Session = Depends(get_db)):
    if not settings.allow_registration:
        raise HTTPException(403, "Registration is disabled; contact the administrator")
    if not payload.name.strip() or not (payload.department or "").strip():
        raise HTTPException(422, "Name and department are required")
    email = str(payload.email).strip().lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
        department=payload.department.strip() if payload.department else None,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    return UserOut.model_validate(user)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginInput, db: Session = Depends(get_db)):
    # Limit simultaneous memory-intensive password verification per worker.
    if not login_slots.acquire(timeout=5):
        raise HTTPException(503, "Login service busy; please retry")
    try:
        email = str(payload.email).strip().lower()
        user = db.scalar(select(User).where(User.email == email))
        if not user or not user.is_active or not verify_password(payload.password,user.password_hash):
            raise HTTPException(401,"Invalid email or password")
        return TokenOut(access_token=create_access_token(user.id,db),user=UserOut.model_validate(user))
    finally:
        login_slots.release()


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)

@router.post("/logout")
def logout(token: str = Depends(oauth2_scheme), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    session = db.get(AuthSession, uuid.UUID(payload["jti"]))
    if session:
        db.delete(session)
        db.commit()
    return {"message": "Signed out"}

@router.get("/config")
def auth_config():
    return {"allow_registration":settings.allow_registration}
