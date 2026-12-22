from sqlalchemy import text
from app.database import engine

def migrate():
    # create_all creates new tables; these statements add columns to an existing starter database.
    with engine.begin() as conn:
        conn.execute(text("ALTER TYPE request_status ADD VALUE IF NOT EXISTS 'WITHDRAWN'"))
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE transfer_requests ADD COLUMN IF NOT EXISTS assigned_department VARCHAR(120)"))
        conn.execute(text("""UPDATE transfer_requests r SET assigned_department=u.department FROM users u
                            WHERE r.student_id=u.id AND r.assigned_department IS NULL"""))
        conn.execute(text("ALTER TABLE transfer_requests ADD COLUMN IF NOT EXISTS coordinator_comment TEXT"))
        conn.execute(text("ALTER TABLE transfer_requests ADD COLUMN IF NOT EXISTS final_comment TEXT"))
        conn.execute(text("ALTER TABLE transfer_requests ADD COLUMN IF NOT EXISTS coordinator_id UUID REFERENCES users(id)"))
        conn.execute(text("ALTER TABLE transfer_requests ADD COLUMN IF NOT EXISTS final_reviewer_id UUID REFERENCES users(id)"))
        conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_pending_student_source_course
            ON transfer_requests (student_id, source_institution_normalized, source_course_code_normalized)
            WHERE current_status IN ('SUBMITTED', 'COORDINATOR_APPROVED')
        """))

        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_mapping_request ON course_mappings(request_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_request_stage_date ON transfer_requests(current_stage, submitted_at)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_request_status_date ON transfer_requests(current_status, submitted_at)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_audit_request_created ON audit_logs(request_id, created_at)"))
