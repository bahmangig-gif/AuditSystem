"""Independent control-deficiency register and traceability (Phase 154)."""
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH


class ControlDeficiencyService:
    SEVERITIES = {"کم", "متوسط", "زیاد", "بحرانی"}
    STATUSES = {"باز", "در حال بررسی", "در انتظار اقدام", "رفع‌شده", "پذیرفته‌شده"}
    TRANSITIONS = {
        "باز": {"در حال بررسی"},
        "در حال بررسی": {"باز", "در انتظار اقدام"},
        "در انتظار اقدام": {"در حال بررسی", "رفع‌شده", "پذیرفته‌شده"},
        "رفع‌شده": {"در حال بررسی"},  # reopening requires a reason and is historic
        "پذیرفته‌شده": {"در حال بررسی"},  # reassessment / withdrawal of acceptance
    }
    LINK_TARGETS = {
        "control": ("deficiency_controls", "control_id", "internal_controls"),
        "risk": ("deficiency_risks", "risk_id", "risks"),
        "test": ("deficiency_tests", "test_id", "audit_tests"),
        "document": ("deficiency_documents", "document_id", "engagement_documents"),
        "finding": ("deficiency_findings", "finding_id", "findings"),
    }

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    @staticmethod
    def _project(conn, project_id):
        if not project_id or not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise ValueError("پرونده حسابرسی معتبر نیست.")

    def create(self, project_id, title, condition, criteria="", cause="", effect="", severity="متوسط", response_approach="", actor_member_id=None):
        title, condition = str(title or "").strip(), str(condition or "").strip()
        if not title or not condition:
            raise ValueError("عنوان و وضعیت مشاهده‌شده نارسایی الزامی است.")
        if severity not in self.SEVERITIES:
            raise ValueError("شدت نارسایی معتبر نیست.")
        with connect(self.db_path) as c:
            self._project(c, project_id)
            cur = c.execute("""INSERT INTO control_deficiencies
                (project_id,title,condition_text,criteria_text,cause_text,effect_text,severity,response_approach)
                VALUES(?,?,?,?,?,?,?,?)""", (project_id,title,condition,str(criteria or ""),str(cause or ""),str(effect or ""),severity,str(response_approach or "")))
            self._history(c, project_id, cur.lastrowid, "CREATED", "ثبت نارسایی کنترل", actor_member_id)
            return cur.lastrowid

    def link(self, project_id, deficiency_id, target_type, target_id, relationship_type="", rationale="", actor_member_id=None):
        if target_type not in self.LINK_TARGETS:
            raise ValueError("نوع ارتباط نارسایی معتبر نیست.")
        table, target_col, target_table = self.LINK_TARGETS[target_type]
        with connect(self.db_path) as c:
            self._project(c, project_id)
            if not c.execute("SELECT 1 FROM control_deficiencies WHERE id=? AND project_id=?", (deficiency_id,project_id)).fetchone():
                raise ValueError("نارسایی در این پرونده یافت نشد.")
            if not c.execute(f"SELECT 1 FROM {target_table} WHERE id=? AND project_id=?", (target_id,project_id)).fetchone():
                raise ValueError("رکورد انتخاب‌شده متعلق به این پرونده نیست.")
            cur = c.execute(f"INSERT OR IGNORE INTO {table}(project_id,deficiency_id,{target_col},relationship_type,rationale) VALUES(?,?,?,?,?)",
                            (project_id,deficiency_id,target_id,str(relationship_type or ""),str(rationale or "")))
            if cur.rowcount:
                self._history(c, project_id, deficiency_id, "LINKED_"+target_type.upper(), f"{target_type}:{target_id} {relationship_type} {rationale}", actor_member_id)
            return bool(cur.rowcount)


    def update_details(self, project_id, deficiency_id, *, title, condition, criteria="", cause="", effect="", severity="متوسط", response_approach="", rationale="", actor_member_id=None):
        """Update the narrative while preserving an auditable before/after record."""
        title, condition = str(title or "").strip(), str(condition or "").strip()
        rationale = str(rationale or "").strip()
        if not title or not condition:
            raise ValueError("عنوان و وضعیت مشاهده‌شده نارسایی الزامی است.")
        if severity not in self.SEVERITIES:
            raise ValueError("شدت نارسایی معتبر نیست.")
        if not rationale:
            raise ValueError("دلیل اصلاح اطلاعات الزامی است.")
        values = (title, condition, str(criteria or ""), str(cause or ""), str(effect or ""), severity, str(response_approach or ""))
        with connect(self.db_path) as c:
            self._project(c, project_id)
            old = c.execute("SELECT title,condition_text,criteria_text,cause_text,effect_text,severity,response_approach FROM control_deficiencies WHERE id=? AND project_id=?", (deficiency_id, project_id)).fetchone()
            if not old:
                raise ValueError("نارسایی در این پرونده یافت نشد.")
            if tuple(old) == values:
                return False
            c.execute("UPDATE control_deficiencies SET title=?,condition_text=?,criteria_text=?,cause_text=?,effect_text=?,severity=?,response_approach=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND project_id=?", (*values, deficiency_id, project_id))
            self._history(c, project_id, deficiency_id, "DETAILS_UPDATED", f"اصلاح شرح نارسایی؛ دلیل: {rationale}", actor_member_id)
            return True

    def unlink(self, project_id, deficiency_id, target_type, link_id, rationale, actor_member_id=None):
        """Remove a relationship, never the target record, and retain the audit trail."""
        if target_type not in self.LINK_TARGETS:
            raise ValueError("نوع ارتباط نارسایی معتبر نیست.")
        rationale = str(rationale or "").strip()
        if not rationale:
            raise ValueError("دلیل قطع ارتباط الزامی است.")
        table, target_col, _ = self.LINK_TARGETS[target_type]
        with connect(self.db_path) as c:
            self._project(c, project_id)
            row = c.execute(f"SELECT {target_col} FROM {table} WHERE id=? AND project_id=? AND deficiency_id=?", (link_id, project_id, deficiency_id)).fetchone()
            if not row:
                raise ValueError("ارتباط انتخاب‌شده یافت نشد.")
            c.execute(f"DELETE FROM {table} WHERE id=? AND project_id=? AND deficiency_id=?", (link_id, project_id, deficiency_id))
            self._history(c, project_id, deficiency_id, "UNLINKED_" + target_type.upper(), f"قطع ارتباط با {target_type} #{row[0]}؛ دلیل: {rationale}", actor_member_id)
            return True

    def update_status(self, project_id, deficiency_id, status, rationale, actor_member_id=None):
        if status not in self.STATUSES:
            raise ValueError("وضعیت نارسایی معتبر نیست.")
        if not str(rationale or "").strip():
            raise ValueError("توضیح تغییر وضعیت الزامی است.")
        with connect(self.db_path) as c:
            self._project(c, project_id)
            row = c.execute("SELECT status FROM control_deficiencies WHERE id=? AND project_id=?", (deficiency_id,project_id)).fetchone()
            if not row:
                raise ValueError("نارسایی در این پرونده یافت نشد.")
            current = row[0]
            if status not in self.TRANSITIONS.get(current, set()):
                raise ValueError(f"تغییر وضعیت از «{current}» به «{status}» مجاز نیست.")
            if status == "رفع‌شده":
                evidence = c.execute("SELECT COUNT(*) FROM deficiency_documents WHERE project_id=? AND deficiency_id=?", (project_id, deficiency_id)).fetchone()[0]
                tests = c.execute("SELECT COUNT(*) FROM deficiency_tests WHERE project_id=? AND deficiency_id=?", (project_id, deficiency_id)).fetchone()[0]
                if not evidence or not tests:
                    raise ValueError("برای رفع‌شده کردن نارسایی، حداقل یک سند شواهد و یک آزمون مرتبط باید متصل باشد.")
            c.execute("UPDATE control_deficiencies SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND project_id=?", (status,deficiency_id,project_id))
            event = "REOPENED" if current in {"رفع‌شده", "پذیرفته‌شده"} and status == "در حال بررسی" else "STATUS_CHANGED"
            self._history(c, project_id, deficiency_id, event, f"{current} → {status}: {rationale}", actor_member_id)
            return True

    def get(self, project_id, deficiency_id):
        with connect(self.db_path) as c:
            row = c.execute("SELECT * FROM control_deficiencies WHERE id=? AND project_id=?", (deficiency_id,project_id)).fetchone()
            if not row:
                return None
            result = dict(zip([x[0] for x in c.execute("SELECT * FROM control_deficiencies LIMIT 0").description], row))
            result["links"] = {}
            for kind, (table, col, _) in self.LINK_TARGETS.items():
                cursor = c.execute(f"SELECT * FROM {table} WHERE project_id=? AND deficiency_id=? ORDER BY id", (project_id,deficiency_id))
                names = [x[0] for x in cursor.description]
                result["links"][kind] = [dict(zip(names, item)) for item in cursor.fetchall()]
            cursor = c.execute("SELECT * FROM control_deficiency_history WHERE project_id=? AND deficiency_id=? ORDER BY id", (project_id,deficiency_id))
            names = [x[0] for x in cursor.description]
            result["history"] = [dict(zip(names, item)) for item in cursor.fetchall()]
            return result

    def list_for_project(self, project_id):
        with connect(self.db_path) as c:
            rows = c.execute("SELECT * FROM control_deficiencies WHERE project_id=? ORDER BY id DESC", (project_id,)).fetchall()
            names = [x[0] for x in c.execute("SELECT * FROM control_deficiencies LIMIT 0").description]
            return [dict(zip(names,row)) for row in rows]

    @staticmethod
    def _history(conn, project_id, deficiency_id, event, detail, actor_member_id):
        conn.execute("INSERT INTO control_deficiency_history(project_id,deficiency_id,event_type,detail,actor_member_id) VALUES(?,?,?,?,?)",
                     (project_id,deficiency_id,event,str(detail or ""),actor_member_id))
