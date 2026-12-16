"""Execution instances created from published checklist template versions (Phase 134)."""
from __future__ import annotations
import uuid
import sqlite3
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH

VALID_RESPONSE_STATUSES = ("بدون پاسخ", "انجام‌شده", "انجام‌نشده", "تاحدی", "موضوعیت ندارد")


class ChecklistInstanceService:
    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    def list_execution_targets(self, audit_entity_id=None):
        """Return selectable permanent files and current projects without mixing their scope."""
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            params = []
            where = ""
            if audit_entity_id is not None:
                where = " WHERE e.id=?"
                params.append(audit_entity_id)
            permanent = [dict(r) for r in conn.execute("""SELECT 'permanent' AS scope,p.id AS target_id,
                e.id AS audit_entity_id,e.legal_name,p.title AS target_title,p.status AS target_status
                FROM permanent_audit_files p JOIN audit_entities e ON e.id=p.audit_entity_id""" + where + " ORDER BY e.legal_name", params).fetchall()]
            current_params = []
            current_where = ""
            if audit_entity_id is not None:
                current_where = " WHERE p.audit_entity_id=?"
                current_params.append(audit_entity_id)
            current = [dict(r) for r in conn.execute("""SELECT 'current' AS scope,p.id AS target_id,
                p.audit_entity_id,e.legal_name,p.name AS target_title,p.status AS target_status
                FROM projects p LEFT JOIN audit_entities e ON e.id=p.audit_entity_id""" + current_where + " ORDER BY p.name", current_params).fetchall()]
            return {"permanent": permanent, "current": current}

    def create_instance(self, template_version_id, scope, target_id, title=None, created_by=""):
        scope = str(scope or "").strip().lower()
        if scope not in ("permanent", "current"):
            raise ValueError("سطح اجرای نمونه باید پرونده دائمی یا پرونده جاری باشد.")
        if not target_id:
            raise ValueError("انتخاب پرونده مقصد الزامی است.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            version = conn.execute("""SELECT v.*,t.code,t.is_active FROM audit_checklist_template_versions v
                JOIN audit_checklist_templates t ON t.id=v.template_id WHERE v.id=?""", (template_version_id,)).fetchone()
            if not version:
                raise ValueError("نسخه الگوی انتخاب‌شده یافت نشد.")
            if version["status"] != "منتشرشده":
                raise ValueError("فقط نسخه منتشرشده قابلیت ایجاد نمونه اجرایی دارد.")
            if not version["is_active"]:
                raise ValueError("الگوی غیرفعال قابل استفاده برای اجرای جدید نیست.")
            if version["allowed_scope"] not in (scope, "both"):
                raise ValueError("دامنه اجرای این نسخه با سطح پرونده انتخاب‌شده مطابقت ندارد.")
            if scope == "permanent":
                target = conn.execute("SELECT id,audit_entity_id FROM permanent_audit_files WHERE id=?", (target_id,)).fetchone()
                if not target:
                    raise ValueError("پرونده دائمی انتخاب‌شده یافت نشد.")
                permanent_file_id, project_id, entity_id = target_id, None, target["audit_entity_id"]
            else:
                target = conn.execute("SELECT id,audit_entity_id FROM projects WHERE id=?", (target_id,)).fetchone()
                if not target:
                    raise ValueError("پرونده جاری انتخاب‌شده یافت نشد.")
                permanent_file_id, project_id, entity_id = None, target_id, target["audit_entity_id"]
            items = conn.execute("SELECT * FROM audit_checklist_template_items WHERE version_id=? ORDER BY item_no", (template_version_id,)).fetchall()
            if not items:
                raise ValueError("نسخه الگو فاقد بند اجرایی است.")
            instance_title = str(title or version["title"]).strip()
            if not instance_title:
                raise ValueError("عنوان نمونه اجرایی الزامی است.")
            cur = conn.execute("""INSERT INTO checklist_instances
                (public_id,template_version_id,template_code,template_title,template_version_no,scope,audit_entity_id,
                 permanent_file_id,project_id,title,created_by)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (str(uuid.uuid4()), template_version_id, version["code"], version["title"], version["version_no"],
                 scope, entity_id, permanent_file_id, project_id, instance_title, str(created_by or "").strip()))
            instance_id = cur.lastrowid
            for item in items:
                item_cur = conn.execute("""INSERT INTO checklist_instance_items
                    (instance_id,source_item_no,item_no,question_text,is_required,guidance)
                    VALUES(?,?,?,?,?,?)""", (instance_id,item["item_no"],item["item_no"],item["question_text"],item["is_required"],item["guidance"]))
                conn.execute("INSERT INTO checklist_instance_responses(instance_item_id) VALUES(?)", (item_cur.lastrowid,))
            conn.execute("INSERT INTO checklist_instance_history(instance_id,action,details,actor) VALUES(?,?,?,?)",
                         (instance_id,"CREATE",f"ایجاد نمونه از {version['code']} نسخه {version['version_no']} در سطح {scope}",str(created_by or "").strip()))
            return {"instance_id": instance_id, "public_id": conn.execute("SELECT public_id FROM checklist_instances WHERE id=?",(instance_id,)).fetchone()[0], "item_count": len(items)}

    def list_instances(self, scope=None, target_id=None):
        clauses, params = [], []
        if scope:
            if scope not in ("permanent", "current"):
                raise ValueError("سطح اجرا معتبر نیست.")
            clauses.append("i.scope=?"); params.append(scope)
        if target_id is not None:
            clauses.append("((i.scope='permanent' AND i.permanent_file_id=?) OR (i.scope='current' AND i.project_id=?))")
            params.extend([target_id,target_id])
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute("""SELECT i.*,e.legal_name,
                (SELECT COUNT(*) FROM checklist_instance_items x WHERE x.instance_id=i.id) AS item_count,
                (SELECT COUNT(*) FROM checklist_instance_items x JOIN checklist_instance_responses r ON r.instance_item_id=x.id
                 WHERE x.instance_id=i.id AND r.response_status IN ('انجام‌شده','موضوعیت ندارد')) AS completed_count
                FROM checklist_instances i LEFT JOIN audit_entities e ON e.id=i.audit_entity_id""" + where + " ORDER BY i.created_at DESC,i.id DESC", params).fetchall()]

    def get_instance(self, instance_id):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM checklist_instances WHERE id=?", (instance_id,)).fetchone()
            if not row:
                return None
            result = dict(row)
            result["items"] = [dict(r) for r in conn.execute("""SELECT x.*,r.response_status,r.explanation,r.evidence_ref,r.owner,r.due_date,r.updated_by,r.updated_at AS response_updated_at
                FROM checklist_instance_items x JOIN checklist_instance_responses r ON r.instance_item_id=x.id
                WHERE x.instance_id=? ORDER BY x.item_no""", (instance_id,)).fetchall()]
            return result

    def save_response(self, instance_item_id, response_status="بدون پاسخ", explanation="", evidence_ref="", owner="", due_date="", actor=""):
        if response_status not in VALID_RESPONSE_STATUSES:
            raise ValueError("وضعیت پاسخ معتبر نیست.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("""SELECT x.instance_id,i.status FROM checklist_instance_items x
                JOIN checklist_instances i ON i.id=x.instance_id WHERE x.id=?""", (instance_item_id,)).fetchone()
            if not row:
                raise ValueError("بند اجرایی یافت نشد.")
            if row["status"] == "بسته‌شده":
                raise ValueError("نمونه اجرایی بسته شده و قابل ویرایش نیست.")
            conn.execute("""UPDATE checklist_instance_responses SET response_status=?,explanation=?,evidence_ref=?,owner=?,due_date=?,updated_by=?,updated_at=CURRENT_TIMESTAMP
                WHERE instance_item_id=?""", (response_status,str(explanation or "").strip(),str(evidence_ref or "").strip(),str(owner or "").strip(),str(due_date or "").strip(),str(actor or "").strip(),instance_item_id))
            conn.execute("UPDATE checklist_instances SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (row["instance_id"],))
            conn.execute("INSERT INTO checklist_instance_history(instance_id,action,details,actor) VALUES(?,?,?,?)",
                         (row["instance_id"],"RESPONSE_UPDATED",f"ثبت پاسخ بند #{instance_item_id}: {response_status}",str(actor or "").strip()))
            return True

    def set_instance_status(self, instance_id, status, actor=""):
        if status not in ("در حال اجرا", "تکمیل‌شده", "بسته‌شده"):
            raise ValueError("وضعیت نمونه اجرایی معتبر نیست.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT status FROM checklist_instances WHERE id=?", (instance_id,)).fetchone()
            if not row:
                raise ValueError("نمونه اجرایی یافت نشد.")
            if row[0] == "بسته‌شده" and status != "بسته‌شده":
                raise ValueError("نمونه بسته‌شده قابل بازگشایی مستقیم نیست.")
            if status in ("تکمیل‌شده", "بسته‌شده"):
                pending = conn.execute("""SELECT COUNT(*) FROM checklist_instance_items x JOIN checklist_instance_responses r ON r.instance_item_id=x.id
                    WHERE x.instance_id=? AND x.is_required=1 AND r.response_status='بدون پاسخ'""", (instance_id,)).fetchone()[0]
                if pending:
                    raise ValueError(f"{pending} بند الزامی هنوز پاسخ ندارد.")
            conn.execute("UPDATE checklist_instances SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (status,instance_id))
            conn.execute("INSERT INTO checklist_instance_history(instance_id,action,details,actor) VALUES(?,?,?,?)",
                         (instance_id,"STATUS_CHANGED",f"تغییر وضعیت به {status}",str(actor or "").strip()))
            return True

    def history(self, instance_id, limit=100):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute("SELECT * FROM checklist_instance_history WHERE instance_id=? ORDER BY id DESC LIMIT ?", (instance_id,max(1,int(limit)))).fetchall()]


    def create_observation(self, instance_item_id, title, description="", *, observation_type="مورد قابل پیگیری",
                           severity="متوسط", risk_id=None, control_id=None, program_id=None, test_id=None, created_by=""):
        """Record a checklist observation and optional current-file traceability links.

        Findings are deliberately not created or linked automatically.
        """
        title = str(title or "").strip()
        if not title:
            raise ValueError("عنوان مورد مشاهده‌شده الزامی است.")
        if severity not in {"کم", "متوسط", "زیاد", "بحرانی"}:
            raise ValueError("شدت مورد مشاهده‌شده معتبر نیست.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            item = conn.execute("""SELECT i.scope,i.project_id,i.status FROM checklist_instance_items x
                JOIN checklist_instances i ON i.id=x.instance_id WHERE x.id=?""", (instance_item_id,)).fetchone()
            if not item:
                raise ValueError("بند اجرایی چک‌لیست یافت نشد.")
            if item["scope"] != "current" or not item["project_id"]:
                raise ValueError("ثبت ارتباط حسابرسی برای چک‌لیست پرونده دائمی مجاز نیست؛ این ارتباط باید در پرونده جاری ثبت شود.")
            if item["status"] == "بسته‌شده":
                raise ValueError("نمونه اجرایی بسته شده و امکان ثبت مورد جدید ندارد.")
            project_id = item["project_id"]
            self._validate_trace_links(conn, project_id, risk_id, control_id, program_id, test_id)
            cur = conn.execute("""INSERT INTO checklist_observations
                (public_id,instance_item_id,project_id,title,description,observation_type,severity,risk_id,control_id,program_id,test_id,created_by)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (str(uuid.uuid4()),instance_item_id,project_id,title,str(description or "").strip(),str(observation_type or "مورد قابل پیگیری").strip(),
                 severity,risk_id,control_id,program_id,test_id,str(created_by or "").strip()))
            observation_id = cur.lastrowid
            conn.execute("INSERT INTO checklist_observation_history(observation_id,action,details,actor) VALUES(?,?,?,?)",
                         (observation_id,"CREATED","ثبت مورد مشاهده‌شده از چک‌لیست؛ بدون تبدیل خودکار به یافته",str(created_by or "").strip()))
            conn.execute("INSERT INTO checklist_instance_history(instance_id,action,details,actor) SELECT instance_id,'OBSERVATION_CREATED',?,? FROM checklist_instance_items WHERE id=?",
                         (f"ثبت مورد مشاهده‌شده #{observation_id}",str(created_by or "").strip(),instance_item_id))
            return observation_id

    @staticmethod
    def _validate_trace_links(conn, project_id, risk_id=None, control_id=None, program_id=None, test_id=None):
        checks = ((risk_id,"risks","ریسک"),(control_id,"internal_controls","کنترل"),(program_id,"audit_programs","برنامه حسابرسی"))
        for entity_id, table, label in checks:
            if entity_id is not None and not conn.execute(f"SELECT 1 FROM {table} WHERE id=? AND project_id=?", (entity_id,project_id)).fetchone():
                raise ValueError(f"{label} انتخاب‌شده متعلق به این پرونده جاری نیست.")
        if test_id is not None:
            if program_id is None:
                raise ValueError("برای اتصال آزمون، انتخاب برنامه حسابرسی الزامی است.")
            if not conn.execute("SELECT 1 FROM audit_tests WHERE id=? AND project_id=? AND program_id=?", (test_id,project_id,program_id)).fetchone():
                raise ValueError("آزمون انتخاب‌شده متعلق به برنامه یا پرونده جاری نیست.")

    def list_observations(self, project_id, instance_item_id=None):
        if not project_id:
            raise ValueError("پرونده جاری مشخص نشده است.")
        sql = """SELECT o.*,r.title AS risk_title,c.title AS control_title,p.title AS program_title,
            t.title AS test_title,f.title AS finding_title,x.item_no,x.question_text
            FROM checklist_observations o JOIN checklist_instance_items x ON x.id=o.instance_item_id
            LEFT JOIN risks r ON r.id=o.risk_id LEFT JOIN internal_controls c ON c.id=o.control_id
            LEFT JOIN audit_programs p ON p.id=o.program_id LEFT JOIN audit_tests t ON t.id=o.test_id
            LEFT JOIN findings f ON f.id=o.finding_id WHERE o.project_id=?"""
        params = [project_id]
        if instance_item_id is not None:
            sql += " AND o.instance_item_id=?"; params.append(instance_item_id)
        sql += " ORDER BY o.id DESC"
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(row) for row in conn.execute(sql,params).fetchall()]

    def link_observation_to_finding(self, observation_id, finding_id, *, rationale, actor=""):
        """Explicitly associate an observation with an existing finding after auditor judgment."""
        rationale = str(rationale or "").strip()
        if not rationale:
            raise ValueError("ثبت دلیل ارجاع به یافته الزامی است.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            obs = conn.execute("""SELECT o.project_id,o.finding_id,i.status AS instance_status
                FROM checklist_observations o JOIN checklist_instance_items x ON x.id=o.instance_item_id
                JOIN checklist_instances i ON i.id=x.instance_id WHERE o.id=?""", (observation_id,)).fetchone()
            if not obs:
                raise ValueError("مورد مشاهده‌شده یافت نشد.")
            if obs["instance_status"] == "بسته‌شده":
                raise ValueError("نمونه اجرایی بسته شده و امکان تغییر ارتباط مورد مشاهده‌شده وجود ندارد.")
            if obs["finding_id"] is not None:
                raise ValueError("این مورد قبلاً به یک یافته متصل شده است.")
            if not conn.execute("SELECT 1 FROM findings WHERE id=? AND project_id=?", (finding_id,obs["project_id"])).fetchone():
                raise ValueError("یافته انتخاب‌شده متعلق به پرونده جاری نیست.")
            conn.execute("UPDATE checklist_observations SET finding_id=?,status='ارجاع‌شده',updated_at=CURRENT_TIMESTAMP WHERE id=?", (finding_id,observation_id))
            detail = f"ارجاع صریح به یافته #{finding_id}؛ دلیل: {rationale}"
            conn.execute("INSERT INTO checklist_observation_history(observation_id,action,details,actor) VALUES(?,?,?,?)",
                         (observation_id,"LINKED_TO_FINDING",detail,str(actor or "").strip()))
            return True

    def update_observation_status(self, observation_id, status, *, note="", actor=""):
        allowed = {"باز", "در حال بررسی", "مرتبط نیست", "ارجاع‌شده", "بسته‌شده"}
        if status not in allowed:
            raise ValueError("وضعیت مورد مشاهده‌شده معتبر نیست.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("""SELECT o.finding_id,i.status AS instance_status FROM checklist_observations o
                JOIN checklist_instance_items x ON x.id=o.instance_item_id JOIN checklist_instances i ON i.id=x.instance_id
                WHERE o.id=?""", (observation_id,)).fetchone()
            if not row:
                raise ValueError("مورد مشاهده‌شده یافت نشد.")
            if row["instance_status"] == "بسته‌شده":
                raise ValueError("نمونه اجرایی بسته شده و امکان تغییر وضعیت مورد مشاهده‌شده وجود ندارد.")
            if status == "ارجاع‌شده" and row["finding_id"] is None:
                raise ValueError("وضعیت ارجاع‌شده فقط پس از اتصال صریح به یک یافته مجاز است.")
            if status == "بسته‌شده" and row["finding_id"] is None and not str(note or "").strip():
                raise ValueError("بستن مورد بدون ارجاع نیازمند ثبت دلیل است.")
            conn.execute("UPDATE checklist_observations SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (status,observation_id))
            conn.execute("INSERT INTO checklist_observation_history(observation_id,action,details,actor) VALUES(?,?,?,?)",
                         (observation_id,"STATUS_CHANGED",f"تغییر وضعیت به {status}؛ {str(note or '').strip()}",str(actor or "").strip()))
            return True

    def observation_history(self, observation_id):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute("SELECT * FROM checklist_observation_history WHERE observation_id=? ORDER BY id DESC", (observation_id,)).fetchall()]
