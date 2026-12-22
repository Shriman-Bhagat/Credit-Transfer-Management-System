import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from app.models import RequestStage, RequestStatus, RequestType, UserRole

class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class UserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: EmailStr
    role: UserRole
    department: str | None
    model_config = ConfigDict(from_attributes=True)

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class RequestOut(BaseModel):
    id: uuid.UUID
    request_number: str
    source_institution: str
    source_course_code: str
    source_course_title: str
    source_credits: int
    request_type: RequestType
    target_course_code: str | None
    current_status: RequestStatus
    current_stage: RequestStage | None
    submitted_at: datetime | None
    document_count: int = 0

class RequestCreated(RequestOut):
    message: str

class RequestSummary(BaseModel):
    total: int
    submitted: int
    coordinator_approved: int
    final_approved: int
    rejected: int

class RegisterInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    department: str | None = Field(default=None, max_length=120)