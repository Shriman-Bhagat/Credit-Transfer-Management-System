from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, and_, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload
from app.config import settings
from app.database import get_db
from app.models import (User, UserRole, TransferRequest, RequestStatus, RequestStage,
    SupportingDocument, LNMIITCourse, CourseMapping, AuditLog, Notification, AcademicRecord, Approval, AuthSession)
from app.security import get_current_user, hash_password
from app.schemas import RegisterInput

router = APIRouter(tags=["workflow and administration"])
STAFF = {UserRole.COORDINATOR, UserRole.HOD_DEAN, UserRole.ACADEMIC_OFFICE, UserRole.ADMIN}

def require(user, roles):
    if user.role not in roles:
        raise HTTPException(403, "You are not authorized to perform this action")

FINAL = (RequestStatus.FINAL_APPROVED, RequestStatus.FINAL_REJECTED, RequestStatus.COORDINATOR_REJECTED)
def same_department(user, r):
    return bool(user.department and r.assigned_department and user.department.lower() == r.assigned_department.lower())

def can_view(user, r):
    if user.role == UserRole.STUDENT: return r.student_id == user.id
    if user.role == UserRole.COORDINATOR:
        return same_department(user, r) and (r.current_stage == RequestStage.COORDINATOR_REVIEW or r.coordinator_id == user.id)
    if user.role == UserRole.HOD_DEAN:
        return r.current_stage == RequestStage.HOD_REVIEW or r.final_reviewer_id == user.id
    if user.role == UserRole.ACADEMIC_OFFICE: return r.current_status in FINAL
    return False

def audit(db, user, req, action, details=""):
    db.add(AuditLog(actor_id=user.id, request_id=req.id if req else None, action=action, details=details))

def notify(db, user_id, req, message):
    db.add(Notification(user_id=user_id, request_id=req.id if req else None, message=message))

def req_out(r):
    return {"id":str(r.id),"request_number":r.request_number,"student_name":r.student.name,
        "student_email":r.student.email,"department":r.assigned_department,"source_institution":r.source_institution,
        "source_course_code":r.source_course_code,"source_course_title":r.source_course_title,
        "source_credits":r.source_credits,"request_type":r.request_type.value,
        "target_course_code":r.target_course_code,"current_status":r.current_status.value,
        "current_stage":r.current_stage.value if r.current_stage else None,
        "submitted_at":r.submitted_at.isoformat(),"coordinator_comment":r.coordinator_comment,
        "final_comment":r.final_comment,"documents":[{"id":str(d.id),"name":d.original_filename,"content_type":d.content_type} for d in r.documents],
        "mappings":[{"id":str(m.id),"course_code":m.course.code,"course_title":m.course.title,
        "target_credits":m.target_credits,"comparison_note":m.comparison_note} for m in r.mappings]}

@router.get("/staff/requests")
def staff_requests(history: bool=False, limit: int=Query(50, ge=1, le=100), offset: int=Query(0, ge=0), user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user, {UserRole.COORDINATOR, UserRole.HOD_DEAN, UserRole.ACADEMIC_OFFICE})
    q=select(TransferRequest).options(joinedload(TransferRequest.student),selectinload(TransferRequest.documents),
        selectinload(TransferRequest.mappings).joinedload(CourseMapping.course)).order_by(TransferRequest.submitted_at.desc(), TransferRequest.id)
    if user.role==UserRole.COORDINATOR:
        q=q.where(TransferRequest.coordinator_id==user.id if history else TransferRequest.current_stage==RequestStage.COORDINATOR_REVIEW)
        q=q.where(func.lower(TransferRequest.assigned_department)==user.department.lower()) if user.department else q.where(False)
    elif user.role==UserRole.HOD_DEAN:
        q=q.where(TransferRequest.final_reviewer_id==user.id if history else TransferRequest.current_stage==RequestStage.HOD_REVIEW)
    elif user.role==UserRole.ACADEMIC_OFFICE:
        q=q.where(TransferRequest.current_status.in_(FINAL))
    rows=db.scalars(q.offset(offset).limit(limit)).all()
    return [req_out(r) for r in rows]

@router.get("/staff/requests/{request_id}")
def staff_request_detail(request_id: uuid.UUID, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user, {UserRole.COORDINATOR, UserRole.HOD_DEAN, UserRole.ACADEMIC_OFFICE})
    r=db.scalar(select(TransferRequest).options(joinedload(TransferRequest.student),selectinload(TransferRequest.documents),
        selectinload(TransferRequest.mappings).joinedload(CourseMapping.course)).where(TransferRequest.id==request_id))
    if not r: raise HTTPException(404,"Request not found")
    if not can_view(user,r): raise HTTPException(403,"Request is not assigned to you")
    result=req_out(r)
    result["history"]=[{"action": x.action, "actor": name, "details": x.details, "created_at":x.created_at.isoformat()}
        for x,name in db.execute(select(AuditLog,User.name).join(User,User.id==AuditLog.actor_id)
            .where(AuditLog.request_id==r.id).order_by(AuditLog.created_at,AuditLog.id)).all()]
    return result

@router.get("/staff/documents/{document_id}")
def get_document(document_id: uuid.UUID, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    d=db.get(SupportingDocument,document_id)
    if not d: raise HTTPException(404,"Document not found")
    r=db.get(TransferRequest,d.request_id)
    if not can_view(user,r): raise HTTPException(403,"Document not assigned to you")
    path=Path(settings.upload_dir).resolve()/d.stored_filename
    if not path.is_file(): raise HTTPException(404,"Stored document unavailable")
    return FileResponse(path,media_type=d.content_type,filename=d.original_filename,headers={"X-Content-Type-Options":"nosniff","Cache-Control":"private, no-store"})

class MappingInput(BaseModel):
    course_id: uuid.UUID
    comparison_note: str | None = Field(default=None,max_length=2000)

class DecisionInput(BaseModel):
    decision: str
    comment: str | None = Field(default=None,max_length=3000)

@router.get("/staff/courses")
def list_courses(user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user, STAFF)
    stmt=select(LNMIITCourse).order_by(LNMIITCourse.code)
    if user.role!=UserRole.ADMIN: stmt=stmt.where(LNMIITCourse.is_active.is_(True))
    rows=db.scalars(stmt).all()
    return [{"id":str(c.id),"code":c.code,"title":c.title,"credits":c.credits,"department":c.department,"is_active":c.is_active} for c in rows]

@router.post("/staff/requests/{request_id}/mapping")
def record_mapping(request_id: uuid.UUID, data: MappingInput, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user,{UserRole.COORDINATOR})
    r=db.scalar(select(TransferRequest).options(joinedload(TransferRequest.student)).where(TransferRequest.id==request_id).with_for_update(of=TransferRequest))
    if not r: raise HTTPException(404,"Request not found")
    if r.current_stage!=RequestStage.COORDINATOR_REVIEW: raise HTTPException(409,"Request is not in coordinator review")
    if not same_department(user,r): raise HTTPException(403,"Not your department")
    c=db.get(LNMIITCourse,data.course_id)
    if not c or not c.is_active: raise HTTPException(404,"LNMIIT course not found")
    existing=db.scalar(select(CourseMapping).where(CourseMapping.request_id==r.id))
    if existing:
        existing.lnmiit_course_id=c.id; existing.source_credits=r.source_credits; existing.target_credits=c.credits
        existing.mapped_by=user.id; existing.comparison_note=data.comparison_note
    else:
        db.add(CourseMapping(request_id=r.id,lnmiit_course_id=c.id,mapped_by=user.id,source_credits=r.source_credits,
            target_credits=c.credits,comparison_note=data.comparison_note))
    r.target_course_code=c.code
    audit(db,user,r,"COURSE_MAPPED",f"{r.source_course_code} mapped to {c.code}; credits {r.source_credits} → {c.credits}")
    db.commit()
    return {"message":"Course mapping saved","target_course_code":c.code,"target_credits":c.credits}

@router.post("/staff/requests/{request_id}/coordinator-decision")
def coordinator_decision(request_id: uuid.UUID, data: DecisionInput, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user,{UserRole.COORDINATOR})
    r=db.scalar(select(TransferRequest).options(joinedload(TransferRequest.student)).where(TransferRequest.id==request_id).with_for_update(of=TransferRequest))
    if not r: raise HTTPException(404,"Request not found")
    if r.current_stage!=RequestStage.COORDINATOR_REVIEW or r.current_status!=RequestStatus.SUBMITTED: raise HTTPException(409,"Request is not awaiting coordinator review")
    if not same_department(user,r): raise HTTPException(403,"Not your department")
    decision=data.decision.upper()
    if decision not in {"APPROVE","REJECT"}: raise HTTPException(422,"Decision must be APPROVE or REJECT")
    if decision=="APPROVE" and not db.scalar(select(CourseMapping.id).where(CourseMapping.request_id==r.id)):
        raise HTTPException(422,"Complete course mapping before approving")
    if decision=="REJECT" and not (data.comment or "").strip(): raise HTTPException(422,"A rejection comment is required")
    r.coordinator_id=user.id; r.coordinator_comment=(data.comment or "").strip() or None
    if decision=="APPROVE" and not db.scalar(select(User.id).where(User.role==UserRole.HOD_DEAN,User.is_active.is_(True)).limit(1)):
        raise HTTPException(409,"No active final reviewer is assigned")
    db.add(Approval(request_id=r.id,stage=RequestStage.COORDINATOR_REVIEW,approver_id=user.id,decision=decision,comments=r.coordinator_comment))
    if decision=="APPROVE":
        r.current_status=RequestStatus.COORDINATOR_APPROVED; r.current_stage=RequestStage.HOD_REVIEW
        notify(db,r.student_id,r,"Your request passed coordinator review and is awaiting HOD/Dean decision.")
        reviewers=db.scalars(select(User).where(User.role==UserRole.HOD_DEAN,User.is_active==True)).all()
        for reviewer in reviewers: notify(db,reviewer.id,r,f"{r.request_number} is awaiting final review.")
    else:
        r.current_status=RequestStatus.COORDINATOR_REJECTED; r.current_stage=None
        notify(db,r.student_id,r,f"Your request was rejected by the coordinator. Reason: {r.coordinator_comment}")
    audit(db,user,r,"COORDINATOR_"+decision,r.coordinator_comment or "Approved")
    db.commit()
    return {"message":"Coordinator decision recorded","status":r.current_status.value,"stage":r.current_stage.value if r.current_stage else None}

@router.post("/staff/requests/{request_id}/final-decision")
def final_decision(request_id: uuid.UUID, data: DecisionInput, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user,{UserRole.HOD_DEAN})
    r=db.scalar(select(TransferRequest).options(joinedload(TransferRequest.student),selectinload(TransferRequest.mappings).joinedload(CourseMapping.course)).where(TransferRequest.id==request_id).with_for_update(of=TransferRequest))
    if not r: raise HTTPException(404,"Request not found")
    if r.current_stage!=RequestStage.HOD_REVIEW or r.current_status!=RequestStatus.COORDINATOR_APPROVED: raise HTTPException(409,"Request is not awaiting final review")
    decision=data.decision.upper()
    if decision not in {"APPROVE","REJECT"}: raise HTTPException(422,"Decision must be APPROVE or REJECT")
    if decision=="REJECT" and not (data.comment or "").strip(): raise HTTPException(422,"A rejection comment is required")
    if decision=="APPROVE" and len(r.mappings)!=1:
        raise HTTPException(409,"Exactly one course mapping is required")
    r.final_reviewer_id=user.id; r.final_comment=(data.comment or "").strip() or None; r.current_stage=None
    db.add(Approval(request_id=r.id,stage=RequestStage.HOD_REVIEW,approver_id=user.id,decision=decision,comments=r.final_comment))
    if decision=="APPROVE":
        r.current_status=RequestStatus.FINAL_APPROVED
        mapping=r.mappings[0]
        db.add(AcademicRecord(request_id=r.id,student_id=r.student_id,source_institution=r.source_institution,
            source_course_code=r.source_course_code,source_course_title=r.source_course_title,
            accepted_course_code=mapping.course.code,
            accepted_credits=mapping.target_credits))
        notify(db,r.student_id,r,"Your credit transfer has received final approval. The Academic Office has been notified.")
        for office in db.scalars(select(User).where(User.role==UserRole.ACADEMIC_OFFICE,User.is_active==True)).all():
            notify(db,office.id,r,f"{r.request_number} is approved and requires academic-record confirmation.")
    else:
        r.current_status=RequestStatus.FINAL_REJECTED
        notify(db,r.student_id,r,f"Your request was rejected at final review. Reason: {r.final_comment}")
    audit(db,user,r,"FINAL_"+decision,r.final_comment or "Approved")
    db.commit()
    return {"message":"Final decision recorded","status":r.current_status.value}

@router.get("/academic-records")
def academic_records(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user,{UserRole.ACADEMIC_OFFICE,UserRole.STUDENT})
    stmt=select(AcademicRecord).order_by(AcademicRecord.created_at.desc(),AcademicRecord.id)
    if user.role==UserRole.STUDENT: stmt=stmt.where(AcademicRecord.student_id==user.id)
    rows=db.scalars(stmt.offset(offset).limit(limit)).all()
    return [{"id":str(x.id),"request_id":str(x.request_id),"student_id":str(x.student_id),
        "source_institution":x.source_institution,"source_course_code":x.source_course_code,
        "source_course_title":x.source_course_title,"accepted_course_code":x.accepted_course_code,
        "accepted_credits":x.accepted_credits,"confirmed":x.confirmed_by is not None,
        "confirmation_note":x.confirmation_note,"created_at":x.created_at.isoformat()} for x in rows]

class RecordConfirm(BaseModel):
    note: str | None = Field(default=None,max_length=2000)

@router.post("/academic-records/{record_id}/confirm")
def confirm_record(record_id: uuid.UUID, data: RecordConfirm, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    require(user,{UserRole.ACADEMIC_OFFICE})
    r=db.scalar(select(AcademicRecord).where(AcademicRecord.id==record_id).with_for_update())
    if not r: raise HTTPException(404,"Academic record not found")
    req=db.get(TransferRequest,r.request_id)
    if req.current_status!=RequestStatus.FINAL_APPROVED: raise HTTPException(409,"Request is not finally approved")
    if r.confirmed_by: raise HTTPException(409,"Record already confirmed; use authorized edit")
    r.confirmed_by=user.id; r.confirmation_note=data.note
    audit(db,user,req,"ACADEMIC_RECORD_CONFIRMED",data.note or "Record confirmed")
    notify(db,r.student_id,req,"Academic Office confirmed your transferred credits.")
    db.commit()
    return {"message":"Academic record confirmed"}

@router.get("/notifications")
def notifications(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    rows=db.scalars(select(Notification).where(Notification.user_id==user.id).order_by(Notification.created_at.desc(),Notification.id).offset(offset).limit(limit)).all()
    return [{"id":str(n.id),"message":n.message,"request_id":str(n.request_id) if n.request_id else None,"is_read":n.is_read,"created_at":n.created_at.isoformat()} for n in rows]

@router.post("/notifications/{notification_id}/read")
def mark_notification(notification_id: uuid.UUID,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    n=db.get(Notification,notification_id)
    if not n or n.user_id!=user.id: raise HTTPException(404,"Notification not found")
    n.is_read=True; db.commit(); return {"message":"Marked as read"}

@router.get("/staff/audit")
def audit_logs(user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    require(user,{UserRole.ADMIN})
    rows=db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(250)).all()
    return [{"id":str(x.id),"actor_id":str(x.actor_id),"request_id":str(x.request_id) if x.request_id else None,
        "action":x.action,"details":x.details,"created_at":x.created_at.isoformat()} for x in rows]

class CourseInput(BaseModel):
    code: str=Field(min_length=1,max_length=40)
    title: str=Field(min_length=2,max_length=200)
    credits: int=Field(ge=1,le=60)
    department: str=Field(min_length=2,max_length=120)

@router.post("/admin/courses")
def create_course(data: CourseInput,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    require(user,{UserRole.ADMIN})
    code=data.code.strip().upper()
    if not code or not data.title.strip() or not data.department.strip(): raise HTTPException(422,"Course details cannot be blank")
    if db.scalar(select(LNMIITCourse).where(LNMIITCourse.code==code)): raise HTTPException(409,"Course code already exists")
    c=LNMIITCourse(code=code,title=data.title.strip(),credits=data.credits,department=data.department.strip())
    db.add(c); audit(db,user,None,"COURSE_CREATED",f"{code} — {data.title}")
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409,"Course code already exists")
    return {"id":str(c.id),"code":c.code,"title":c.title,"credits":c.credits,"department":c.department}

@router.get("/admin/users")
def admin_users(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    require(user,{UserRole.ADMIN})
    return [{"id":str(x.id),"name":x.name,"email":x.email,"role":x.role.value,"department":x.department,"is_active":x.is_active} for x in db.scalars(select(User).order_by(User.name,User.id).offset(offset).limit(limit)).all()]

class UserUpdate(BaseModel):
    role: str
    department: str | None = Field(default=None,max_length=120)
    is_active: bool = True

@router.patch("/admin/users/{user_id}")
def update_user(user_id: uuid.UUID,data: UserUpdate,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    require(user,{UserRole.ADMIN})
    target=db.get(User,user_id)
    if not target: raise HTTPException(404,"User not found")
    if target.id==user.id and (data.role!="ADMIN" or not data.is_active): raise HTTPException(409,"Cannot disable or demote your own administrator account")
    if data.role in {"STUDENT","COORDINATOR"} and not (data.department or "").strip(): raise HTTPException(422,"Department required")
    try: target.role=UserRole(data.role)
    except ValueError: raise HTTPException(422,"Invalid role")
    target.department=(data.department or "").strip() or None; target.is_active=data.is_active
    db.execute(delete(AuthSession).where(AuthSession.user_id==target.id))
    audit(db,user,None,"USER_UPDATED",f"{target.email}: role={target.role.value}, department={target.department}, active={target.is_active}")
    db.commit(); return {"message":"User updated"}


def date_window(stmt, column, start_date, end_date):
    if start_date and end_date and end_date<start_date: raise HTTPException(422,"End date must not precede start date")
    zone=ZoneInfo("Asia/Kolkata")
    if start_date: stmt=stmt.where(column>=datetime.combine(start_date,time.min,zone))
    if end_date:
        if end_date==date.max: raise HTTPException(422,"End date out of range")
        stmt=stmt.where(column<datetime.combine(end_date+timedelta(days=1),time.min,zone))
    return stmt

@router.get("/staff/search")
def search_requests(q: str=Query("",max_length=200),status: RequestStatus|None=None,department:str|None=None,
                    start_date:date|None=None,end_date:date|None=None,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),
                    user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require(user,{UserRole.ACADEMIC_OFFICE})
    stmt=select(TransferRequest).join(User,TransferRequest.student_id==User.id).options(joinedload(TransferRequest.student)).where(
        TransferRequest.current_status.in_(FINAL)).order_by(TransferRequest.submitted_at.desc(),TransferRequest.id)
    if q.strip():
        term=f"%{q.strip()}%"
        stmt=stmt.where(or_(TransferRequest.request_number.ilike(term),TransferRequest.source_course_code.ilike(term),
            TransferRequest.source_course_title.ilike(term),User.name.ilike(term),User.email.ilike(term)))
    if status: stmt=stmt.where(TransferRequest.current_status==status)
    if department: stmt=stmt.where(func.lower(TransferRequest.assigned_department)==department.strip().lower())
    stmt=date_window(stmt,TransferRequest.submitted_at,start_date,end_date)
    return [{"id":str(r.id),"request_number":r.request_number,"student":r.student.name,"email":r.student.email,
        "source_course":r.source_course_title,"status":r.current_status.value,"submitted_at":r.submitted_at.isoformat()}
        for r in db.scalars(stmt.offset(offset).limit(limit)).all()]

@router.get("/staff/reports")
def workflow_report(start_date:date|None=None,end_date:date|None=None,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require(user,{UserRole.ACADEMIC_OFFICE,UserRole.ADMIN})
    q=select(TransferRequest.current_status,func.count(TransferRequest.id)).group_by(TransferRequest.current_status)
    if start_date or end_date:
        terminal=select(AuditLog.request_id).where(AuditLog.action.in_(["COORDINATOR_REJECT","FINAL_APPROVE","FINAL_REJECT"]))
        terminal=date_window(terminal,AuditLog.created_at,start_date,end_date)
        q=q.where(TransferRequest.id.in_(terminal),TransferRequest.current_status.in_(FINAL))
    counts={s.value:n for s,n in db.execute(q).all()}
    return {"total":sum(counts.values()),"by_status":counts,"pending_coordinator":counts.get("SUBMITTED",0),
        "pending_final":counts.get("COORDINATOR_APPROVED",0),"approved":counts.get("FINAL_APPROVED",0),
        "rejected":counts.get("COORDINATOR_REJECTED",0)+counts.get("FINAL_REJECTED",0),
        "start_date":start_date,"end_date":end_date}

class RecordUpdate(BaseModel):
    accepted_course_code: str | None = Field(default=None,max_length=80)
    accepted_credits: int | None = Field(default=None,ge=1,le=60)
    confirmation_note: str | None = Field(default=None,max_length=2000)

@router.patch("/academic-records/{record_id}")
def update_record(record_id: uuid.UUID,data: RecordUpdate,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    require(user,{UserRole.ACADEMIC_OFFICE})
    record=db.scalar(select(AcademicRecord).where(AcademicRecord.id==record_id).with_for_update())
    if not record: raise HTTPException(404,"Academic record not found")
    req=db.get(TransferRequest,record.request_id)
    if req.current_status!=RequestStatus.FINAL_APPROVED: raise HTTPException(409,"Request is not finally approved")
    if not record.confirmed_by: raise HTTPException(409,"Confirm the record before editing it")
    if not (data.confirmation_note or "").strip(): raise HTTPException(422,"Provide a reason for the change")
    old=f"{record.accepted_course_code}: {record.accepted_credits} credits"
    if data.accepted_course_code is not None:
        code=data.accepted_course_code.strip().upper()
        if not db.scalar(select(LNMIITCourse.id).where(LNMIITCourse.code==code)):
            raise HTTPException(422,"Unknown LNMIIT course")
        record.accepted_course_code=code
    if data.accepted_credits is not None: record.accepted_credits=data.accepted_credits
    record.confirmation_note=data.confirmation_note
    record.confirmed_by=user.id
    audit(db,user,req,"ACADEMIC_RECORD_UPDATED",f"{old} -> {record.accepted_course_code}: {record.accepted_credits} credits; reason: {data.confirmation_note}")
    notify(db,record.student_id,req,"Academic Office updated your transferred credits.")
    db.commit()
    return {"message":"Academic record updated"}

class CourseUpdate(BaseModel):
    title: str = Field(min_length=2,max_length=200)
    credits: int = Field(ge=1,le=60)
    department: str = Field(min_length=2,max_length=120)
    is_active: bool=True

@router.patch("/admin/courses/{course_id}")
def update_course(course_id:uuid.UUID,data:CourseUpdate,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require(user,{UserRole.ADMIN})
    c=db.get(LNMIITCourse,course_id)
    if not c: raise HTTPException(404,"Course not found")
    if not data.title.strip() or not data.department.strip(): raise HTTPException(422,"Course details cannot be blank")
    old=f"{c.title}, {c.credits}, {c.department}, active={c.is_active}"
    c.title=data.title.strip(); c.credits=data.credits; c.department=data.department.strip(); c.is_active=data.is_active
    audit(db,user,None,"COURSE_UPDATED",f"{c.code}: {old} -> {c.title}, {c.credits}, {c.department}, active={c.is_active}")
    db.commit()
    return {"message":"Course updated"}

@router.post("/admin/users",status_code=201)
def create_user(data:RegisterInput,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require(user,{UserRole.ADMIN})
    if not data.name.strip() or not (data.department or "").strip(): raise HTTPException(422,"Name and department required")
    target=User(name=data.name.strip(),email=str(data.email).lower(),password_hash=hash_password(data.password),role=UserRole.STUDENT,department=data.department.strip())
    db.add(target); audit(db,user,None,"USER_CREATED",target.email)
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409,"Email already registered")
    return {"id":str(target.id),"message":"Account created; assign its role separately"}
