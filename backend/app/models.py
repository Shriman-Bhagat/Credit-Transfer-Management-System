import enum, uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

def utc_now():
    return datetime.now(timezone.utc)

class UserRole(str, enum.Enum):
    STUDENT = "STUDENT"
    COORDINATOR = "COORDINATOR"
    HOD_DEAN = "HOD_DEAN"
    ACADEMIC_OFFICE = "ACADEMIC_OFFICE"
    ADMIN = "ADMIN"

class RequestType(str, enum.Enum):
    TRANSFER_ADMISSION = "TRANSFER_ADMISSION"
    EXCHANGE = "EXCHANGE"
    ELECTIVE = "ELECTIVE"

class RequestStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    COORDINATOR_APPROVED = "COORDINATOR_APPROVED"
    COORDINATOR_REJECTED = "COORDINATOR_REJECTED"
    FINAL_APPROVED = "FINAL_APPROVED"
    FINAL_REJECTED = "FINAL_REJECTED"
    WITHDRAWN = "WITHDRAWN"

class RequestStage(str, enum.Enum):
    COORDINATOR_REVIEW = "COORDINATOR_REVIEW"
    HOD_REVIEW = "HOD_REVIEW"

class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name="user_role"))
    department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    requests: Mapped[list["TransferRequest"]] = relationship(
    back_populates="student",
    foreign_keys="TransferRequest.student_id"
)

class TransferRequest(Base):
    __tablename__ = "transfer_requests"
    __table_args__ = (Index("ix_request_stage_date", "current_stage", "submitted_at"), Index("ix_request_status_date", "current_status", "submitted_at"))
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    assigned_department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source_institution: Mapped[str] = mapped_column(String(200))
    source_institution_normalized: Mapped[str] = mapped_column(String(200))
    source_course_code: Mapped[str] = mapped_column(String(80))
    source_course_code_normalized: Mapped[str] = mapped_column(String(80))
    source_course_title: Mapped[str] = mapped_column(String(200))
    source_credits: Mapped[int] = mapped_column(Integer)
    request_type: Mapped[RequestType] = mapped_column(Enum(RequestType, name="request_type"))
    target_course_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    current_status: Mapped[RequestStatus] = mapped_column(Enum(RequestStatus, name="request_status"), default=RequestStatus.SUBMITTED)
    current_stage: Mapped[RequestStage | None] = mapped_column(Enum(RequestStage, name="request_stage"), nullable=True)
    coordinator_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    coordinator_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    final_reviewer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    student: Mapped[User] = relationship(back_populates="requests", foreign_keys=[student_id])
    documents: Mapped[list["SupportingDocument"]] = relationship(back_populates="transfer_request", cascade="all, delete-orphan")
    mappings: Mapped[list["CourseMapping"]] = relationship(back_populates="transfer_request", cascade="all, delete-orphan")

class SupportingDocument(Base):
    __tablename__ = "supporting_documents"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transfer_requests.id", ondelete="CASCADE"), index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True)
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    transfer_request: Mapped[TransferRequest] = relationship(back_populates="documents")

class LNMIITCourse(Base):
    __tablename__ = "lnmiit_courses"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    credits: Mapped[int] = mapped_column(Integer)
    department: Mapped[str] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class CourseMapping(Base):
    __tablename__ = "course_mappings"
    __table_args__ = (UniqueConstraint("request_id", name="uq_mapping_request"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transfer_requests.id", ondelete="CASCADE"), index=True)
    lnmiit_course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lnmiit_courses.id"))
    mapped_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    source_credits: Mapped[int] = mapped_column(Integer)
    target_credits: Mapped[int] = mapped_column(Integer)
    comparison_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    transfer_request: Mapped[TransferRequest] = relationship(back_populates="mappings")
    course: Mapped[LNMIITCourse] = relationship()

class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_request_created", "request_id", "created_at"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    request_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transfer_requests.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    request_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transfer_requests.id"), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

class AcademicRecord(Base):
    __tablename__ = "academic_records"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transfer_requests.id"), unique=True)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    source_institution: Mapped[str] = mapped_column(String(200))
    source_course_code: Mapped[str] = mapped_column(String(80))
    source_course_title: Mapped[str] = mapped_column(String(200))
    accepted_course_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    accepted_credits: Mapped[int] = mapped_column(Integer)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    confirmation_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (UniqueConstraint("request_id", "stage", name="uq_approval_stage"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transfer_requests.id"), index=True)
    stage: Mapped[RequestStage] = mapped_column(Enum(RequestStage, name="request_stage"))
    approver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(10))
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
