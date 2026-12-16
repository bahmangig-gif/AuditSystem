"""Client-level audit entity and permanent-file operations (Phase 132)."""
from database.connection import connect
import uuid


class AuditEntityService:
    def create_entity(self, legal_name, entity_code="", national_id="", entity_type="", industry="", address="", description=""):
        legal_name = (legal_name or "").strip()
        if not legal_name:
            raise ValueError("نام شرکت یا مؤسسه الزامی است.")
        with connect() as conn:
            cur = conn.execute(
                "INSERT INTO audit_entities(public_id, legal_name, entity_code, national_id, entity_type, industry, address, description) VALUES(?,?,?,?,?,?,?,?)",
                (str(uuid.uuid4()), legal_name, entity_code.strip(), national_id.strip(), entity_type.strip(), industry.strip(), address.strip(), description.strip()),
            )
            entity_id = cur.lastrowid
            file_cur = conn.execute(
                "INSERT INTO permanent_audit_files(public_id, audit_entity_id) VALUES(?, ?)",
                (str(uuid.uuid4()), entity_id),
            )
            conn.execute(
                "INSERT INTO audit_entity_history(audit_entity_id, event_type, details) VALUES(?, 'ENTITY_CREATED', ?)",
                (entity_id, "ایجاد واحد مورد رسیدگی و پرونده دائمی"),
            )
            return {"audit_entity_id": entity_id, "permanent_file_id": file_cur.lastrowid}

    def list_entities(self, keyword=""):
        keyword = f"%{(keyword or '').strip()}%"
        with connect() as conn:
            return conn.execute("""
                SELECT e.id, e.public_id, e.legal_name, e.entity_code, e.national_id, e.entity_type, e.industry, e.status,
                       p.id AS permanent_file_id, COUNT(DISTINCT pr.id) AS project_count
                FROM audit_entities e
                LEFT JOIN permanent_audit_files p ON p.audit_entity_id = e.id
                LEFT JOIN projects pr ON pr.audit_entity_id = e.id
                WHERE e.legal_name LIKE ? OR e.entity_code LIKE ? OR e.national_id LIKE ?
                GROUP BY e.id ORDER BY e.legal_name COLLATE NOCASE
            """, (keyword, keyword, keyword)).fetchall()

    def get_entity(self, audit_entity_id):
        with connect() as conn:
            return conn.execute("""
                SELECT e.*, p.id AS permanent_file_id, p.public_id AS permanent_file_public_id, p.status AS permanent_file_status
                FROM audit_entities e LEFT JOIN permanent_audit_files p ON p.audit_entity_id=e.id WHERE e.id=?
            """, (audit_entity_id,)).fetchone()

    def attach_project(self, audit_entity_id, project_id, actor_member_id=None):
        with connect() as conn:
            entity = conn.execute("SELECT id FROM audit_entities WHERE id=?", (audit_entity_id,)).fetchone()
            project = conn.execute("SELECT id, audit_entity_id FROM projects WHERE id=?", (project_id,)).fetchone()
            if not entity:
                raise ValueError("شرکت یا مؤسسه موردنظر پیدا نشد.")
            if not project:
                raise ValueError("پرونده حسابرسی موردنظر پیدا نشد.")
            if project[1] is not None and project[1] != audit_entity_id:
                raise ValueError("این پرونده قبلاً به واحد مورد رسیدگی دیگری متصل شده است.")
            conn.execute("UPDATE projects SET audit_entity_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (audit_entity_id, project_id))
            conn.execute("INSERT INTO audit_entity_history(audit_entity_id,event_type,details,actor_member_id) VALUES(?,?,?,?)",
                         (audit_entity_id, "PROJECT_ATTACHED", f"اتصال پرونده حسابرسی #{project_id}", actor_member_id))
            return True

    def detach_project(self, project_id, actor_member_id=None):
        with connect() as conn:
            row = conn.execute("SELECT audit_entity_id FROM projects WHERE id=?", (project_id,)).fetchone()
            if not row:
                raise ValueError("پرونده حسابرسی موردنظر پیدا نشد.")
            if row[0] is None:
                return False
            conn.execute("UPDATE projects SET audit_entity_id=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?", (project_id,))
            conn.execute("INSERT INTO audit_entity_history(audit_entity_id,event_type,details,actor_member_id) VALUES(?,?,?,?)",
                         (row[0], "PROJECT_DETACHED", f"قطع ارتباط پرونده حسابرسی #{project_id}", actor_member_id))
            return True
