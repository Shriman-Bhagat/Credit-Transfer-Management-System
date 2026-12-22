import uuid
from pathlib import Path
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Query
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from app.config import settings
from app.database import get_db
from app.models import (RequestStage, RequestStatus, RequestType, SupportingDocument, TransferRequest,
                        User, UserRole, Notification, AuditLog, CourseMapping, AcademicRecord)
from app.schemas import RequestCreated, RequestOut, RequestSummary
from app.security import get_current_user

router = APIRouter(prefix="/requests", tags=["transfer requests"])
SIGNATURES = {"application/pdf": (b"%PDF-", ".pdf"), "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
              "image/png": (b"\x89PNG\r\n\x1a\n", ".png")}
PENDING = [RequestStatus.SUBMITTED, RequestStatus.COORDINATOR_APPROVED]

def student_only(user):
    if user.role != UserRole.STUDENT:
        raise HTTPException(403, "Student access required")

def output(r, message=None):
    data = dict(id=r.id, request_number=r.request_number, source_institution=r.source_institution,
        source_course_code=r.source_course_code, source_course_title=r.source_course_title,
        source_credits=r.source_credits, request_type=r.request_type, target_course_code=r.target_course_code,
        current_status=r.current_status, current_stage=r.current_stage,
        submitted_at=None if r.current_status == RequestStatus.DRAFT else r.submitted_at,
        document_count=len(r.documents))
    if message: data["message"] = message
    return data

def owned(db, user, request_id, lock=False):
    q = select(TransferRequest).where(TransferRequest.id == request_id, TransferRequest.student_id == user.id)
    if lock: q = q.with_for_update()
    row = db.scalar(q)
    if not row: raise HTTPException(404, "Request not found")
    return row

@router.post("", response_model=RequestCreated, status_code=201)
def submit_request(
    source_institution: str = Form("", max_length=200),
    source_course_code: str = Form("", max_length=80),
    source_course_title: str = Form("", max_length=200),
    source_credits: int = Form(0, ge=0, le=60),
    request_type: RequestType = Form(RequestType.EXCHANGE),
    target_course_code: str | None = Form(None, max_length=80),
    documents: list[UploadFile] | None = File(None),
    draft: bool = False, draft_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    student_only(user)
    documents = documents or []
    institution, code, title = source_institution.strip(), source_course_code.strip(), source_course_title.strip()
    r = owned(db, user, draft_id, True) if draft_id else None
    if r and r.current_status != RequestStatus.DRAFT:
        raise HTTPException(409, "Only drafts can be edited or submitted")
    if len(documents) + (len(r.documents) if r else 0) > settings.max_upload_files:
        raise HTTPException(422, f"Maximum {settings.max_upload_files} files per request")
    reviewers = []
    if not draft:
        if len(institution) < 2 or not code or len(title) < 2 or source_credits < 1:
            raise HTTPException(422, "Complete all required course details and enter positive credits")
        if not documents and not (r and r.documents):
            raise HTTPException(422, "Attach at least one supporting document")
        duplicate = db.scalar(select(TransferRequest.id).where(
            TransferRequest.student_id == user.id,
            TransferRequest.source_institution_normalized == institution.lower(),
            TransferRequest.source_course_code_normalized == code.lower(),
            TransferRequest.current_status.in_(PENDING)).limit(1))
        if duplicate: raise HTTPException(409, "A pending request already exists for this source course")
        if user.department:
            reviewers = db.scalars(select(User).where(User.role == UserRole.COORDINATOR, User.is_active.is_(True),
                func.lower(User.department) == user.department.lower())).all()
        if not reviewers: raise HTTPException(409, "No coordinator is assigned to your department; contact the office")
    root = Path(settings.upload_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    created_paths = []
    try:
        now = datetime.now(timezone.utc)
        if r is None:
            r = TransferRequest(student_id=user.id, request_number="CTMS-" + uuid.uuid4().hex[:20].upper())
            db.add(r)
        r.source_institution, r.source_course_code, r.source_course_title = institution, code, title
        r.source_institution_normalized, r.source_course_code_normalized = institution.lower(), code.lower()
        r.source_credits, r.request_type = source_credits, request_type
        r.target_course_code = (target_course_code or "").strip() or None
        r.assigned_department = user.department
        r.current_status = RequestStatus.DRAFT if draft else RequestStatus.SUBMITTED
        r.current_stage = None if draft else RequestStage.COORDINATOR_REVIEW
        r.submitted_at = now
        db.flush()
        for upload in documents:
            signature = SIGNATURES.get(upload.content_type)
            if not signature: raise HTTPException(415, "Only PDF, JPG and PNG documents are allowed")
            content = upload.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
            if not content: raise HTTPException(422, "Empty document")
            if len(content) > settings.max_upload_mb * 1024 * 1024:
                raise HTTPException(413, f"Each file must be at most {settings.max_upload_mb} MB")
            if not content.startswith(signature[0]): raise HTTPException(415, "File content does not match its declared type")
            filename = uuid.uuid4().hex + signature[1]
            path = root / filename
            created_paths.append(path)
            with path.open("xb") as file: file.write(content)
            db.add(SupportingDocument(request_id=r.id, original_filename=Path(upload.filename or "document").name[:255],
                stored_filename=filename, content_type=upload.content_type, size_bytes=len(content)))
        if not draft:
            for reviewer in reviewers:
                db.add(Notification(user_id=reviewer.id, request_id=r.id, message=f"{r.request_number} is awaiting coordinator review."))
            db.add(Notification(user_id=user.id, request_id=r.id, message=f"{r.request_number} submitted successfully."))
        db.add(AuditLog(actor_id=user.id, request_id=r.id, action="DRAFT_SAVED" if draft else "REQUEST_SUBMITTED",
            details="Draft saved." if draft else "Student submitted a transfer request."))
        db.commit()
    except Exception as exc:
        db.rollback()
        for path in created_paths: path.unlink(missing_ok=True)
        if isinstance(exc, HTTPException): raise
        if isinstance(exc, IntegrityError): raise HTTPException(409, "Conflicting request detected") from exc
        raise HTTPException(500, "Could not save the request. Please try again.") from exc
    finally:
        for upload in documents: upload.file.close()
    db.refresh(r)
    return output(r, "Draft saved" if draft else "Request submitted successfully")

@router.post("/{request_id}/withdraw")
def withdraw_request(request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student_only(user)
    r = owned(db, user, request_id, True)
    if r.current_status not in PENDING:
        raise HTTPException(409, "Only pending requests can be withdrawn")
    reviewers = db.scalars(select(User).where(User.role == (UserRole.COORDINATOR if r.current_stage == RequestStage.COORDINATOR_REVIEW else UserRole.HOD_DEAN),
        User.is_active.is_(True))).all()
    for reviewer in reviewers:
        if reviewer.role == UserRole.HOD_DEAN or (reviewer.department and r.assigned_department and reviewer.department.lower() == r.assigned_department.lower()):
            db.add(Notification(user_id=reviewer.id, request_id=r.id, message=f"{r.request_number} was withdrawn."))
    r.current_status, r.current_stage = RequestStatus.WITHDRAWN, None
    db.add(AuditLog(actor_id=user.id, request_id=r.id, action="REQUEST_WITHDRAWN", details="Student withdrew pending request."))
    db.add(Notification(user_id=user.id, request_id=r.id, message=f"{r.request_number} withdrawn."))
    db.commit()
    return {"message": "Request withdrawn"}

@router.get("", response_model=list[RequestOut])
def list_requests(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student_only(user)
    rows = db.scalars(select(TransferRequest).options(selectinload(TransferRequest.documents))
        .where(TransferRequest.student_id == user.id).order_by(TransferRequest.created_at.desc(), TransferRequest.id)
        .offset(offset).limit(limit)).all()
    return [output(r) for r in rows]

@router.get("/summary", response_model=RequestSummary)
def student_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student_only(user)
    counts = dict(db.execute(select(TransferRequest.current_status, func.count(TransferRequest.id))
        .where(TransferRequest.student_id == user.id).group_by(TransferRequest.current_status)).all())
    return RequestSummary(total=sum(counts.values()), submitted=counts.get(RequestStatus.SUBMITTED, 0),
        coordinator_approved=counts.get(RequestStatus.COORDINATOR_APPROVED, 0),
        final_approved=counts.get(RequestStatus.FINAL_APPROVED, 0),
        rejected=counts.get(RequestStatus.COORDINATOR_REJECTED, 0) + counts.get(RequestStatus.FINAL_REJECTED, 0))

@router.get("/{request_id}")
def get_student_request(request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student_only(user)
    r = owned(db, user, request_id)
    logs = db.execute(select(AuditLog, User.name).join(User, User.id == AuditLog.actor_id)
        .where(AuditLog.request_id == r.id).order_by(AuditLog.created_at, AuditLog.id)).all()
    data = output(r)
    data.update({"coordinator_comment": r.coordinator_comment, "final_comment": r.final_comment,
        "documents": [{"id": str(d.id), "name": d.original_filename} for d in r.documents],
        "mappings": [{"course_code": m.course.code, "course_title": m.course.title, "target_credits": m.target_credits,
                      "comparison_note": m.comparison_note} for m in r.mappings],
        "history": [{"action": x.action, "actor": name, "details": x.details, "created_at": x.created_at.isoformat()} for x, name in logs]})
    return data

@router.delete("/{request_id}/documents/{document_id}")
def delete_draft_document(request_id: uuid.UUID, document_id: uuid.UUID,
                          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student_only(user)
    r = owned(db,user,request_id,True)
    if r.current_status != RequestStatus.DRAFT: raise HTTPException(409,"Only draft documents can be removed")
    d = db.get(SupportingDocument,document_id)
    if not d or d.request_id != r.id: raise HTTPException(404,"Document not found")
    path=Path(settings.upload_dir).resolve()/d.stored_filename
    db.delete(d)
    db.add(AuditLog(actor_id=user.id,request_id=r.id,action="DRAFT_DOCUMENT_REMOVED",details="Student removed a draft attachment."))
    db.commit()
    path.unlink(missing_ok=True)
    return {"message":"Attachment removed"}
