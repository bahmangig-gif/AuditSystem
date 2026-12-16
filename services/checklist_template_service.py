"""Independent, versioned audit checklist template catalog (Phase 133)."""
from __future__ import annotations

import uuid
import sqlite3
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH


VALID_SCOPES = ("permanent", "current", "both")
SCOPE_LABELS = {
    "permanent": "پرونده دائمی",
    "current": "پرونده جاری",
    "both": "هر دو سطح",
}


class ChecklistTemplateService:
    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    @staticmethod
    def _clean_items(items):
        cleaned = []
        for item in items or []:
            if isinstance(item, str):
                question, guidance, required = item, "", True
            elif isinstance(item, dict):
                question = item.get("question_text") or item.get("question") or ""
                guidance = item.get("guidance") or ""
                required = bool(item.get("is_required", True))
            else:
                raise ValueError("ساختار بند چک‌لیست معتبر نیست.")
            question = str(question).strip()
            if question:
                cleaned.append({"question_text": question, "guidance": str(guidance).strip(), "is_required": required})
        return cleaned

    @staticmethod
    def _validate_scope(scope):
        scope = str(scope or "both").strip().lower()
        if scope not in VALID_SCOPES:
            raise ValueError("سطح اجرای الگو باید پرونده دائمی، پرونده جاری یا هر دو باشد.")
        return scope

    def ensure_default_templates(self):
        """Import built-in templates into the catalog once; legacy project checklists remain untouched."""
        from services.audit_checklist_service import DEFAULT_CHECKLIST_TEMPLATES
        created = []
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            for template in DEFAULT_CHECKLIST_TEMPLATES:
                exists = conn.execute("SELECT id FROM audit_checklist_templates WHERE code=?", (template["code"],)).fetchone()
                if exists:
                    continue
                scope = "both" if template["code"] in {"CHK-PLAN", "CHK-IC", "CHK-FA"} else "current"
                cur = conn.execute(
                    """INSERT INTO audit_checklist_templates(public_id,code,title,category,description,created_by)
                       VALUES(?,?,?,?,?,?)""",
                    (str(uuid.uuid4()), template["code"], template["title"], template["category"], template["description"], "سیستم"),
                )
                template_id = cur.lastrowid
                version_cur = conn.execute(
                    """INSERT INTO audit_checklist_template_versions
                       (public_id,template_id,version_no,status,title,category,description,allowed_scope,created_by,published_at)
                       VALUES(?,?,1,'پیش‌نویس',?,?,?,?,?,NULL)""",
                    (str(uuid.uuid4()), template_id, template["title"], template["category"], template["description"], scope, "سیستم"),
                )
                version_id = version_cur.lastrowid
                for idx, question in enumerate(template["items"], 1):
                    conn.execute(
                        "INSERT INTO audit_checklist_template_items(version_id,item_no,question_text) VALUES(?,?,?)",
                        (version_id, idx, question),
                    )
                conn.execute("UPDATE audit_checklist_template_versions SET status='منتشرشده',published_at=CURRENT_TIMESTAMP WHERE id=?", (version_id,))
                conn.execute(
                    "INSERT INTO audit_checklist_template_history(template_id,version_id,action,details,actor) VALUES(?,?,?,?,?)",
                    (template_id, version_id, "SEED_DEFAULT", "ایجاد نسخه استاندارد اولیه", "سیستم"),
                )
                created.append(template_id)
        return created

    def list_templates(self, keyword="", category=None, include_inactive=False):
        self.ensure_default_templates()
        keyword = f"%{str(keyword or '').strip()}%"
        clauses = ["(t.title LIKE ? OR t.code LIKE ? OR t.description LIKE ?)"]
        params = [keyword, keyword, keyword]
        if not include_inactive:
            clauses.append("t.is_active=1")
        if category and category != "همه":
            clauses.append("t.category=?")
            params.append(category)
        where = " AND ".join(clauses)
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(f"""
                SELECT t.id,t.public_id,t.code,t.title,t.category,t.description,t.is_active,
                       v.id AS latest_version_id,v.version_no,v.status AS version_status,v.allowed_scope,
                       (SELECT vp.id FROM audit_checklist_template_versions vp WHERE vp.template_id=t.id AND vp.status='منتشرشده' ORDER BY vp.version_no DESC LIMIT 1) AS latest_published_version_id,
                       (SELECT COUNT(*) FROM audit_checklist_template_items i WHERE i.version_id=v.id) AS item_count
                FROM audit_checklist_templates t
                LEFT JOIN audit_checklist_template_versions v ON v.id=(
                    SELECT v2.id FROM audit_checklist_template_versions v2
                    WHERE v2.template_id=t.id ORDER BY v2.version_no DESC LIMIT 1)
                WHERE {where} ORDER BY t.category,t.title COLLATE NOCASE
            """, params).fetchall()
            return [dict(row) for row in rows]

    def get_version(self, version_id):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("""
                SELECT v.*,t.code,t.is_active,t.public_id AS template_public_id
                FROM audit_checklist_template_versions v
                JOIN audit_checklist_templates t ON t.id=v.template_id WHERE v.id=?
            """, (version_id,)).fetchone()
            if not row:
                return None
            result = dict(row)
            result["items"] = [dict(x) for x in conn.execute(
                "SELECT item_no,question_text,is_required,guidance FROM audit_checklist_template_items WHERE version_id=? ORDER BY item_no",
                (version_id,),
            ).fetchall()]
            return result

    def create_template(self, code, title, category="عمومی", description="", allowed_scope="both", items=None, created_by=""):
        code = str(code or "").strip().upper()
        title = str(title or "").strip()
        if not code or not title:
            raise ValueError("کد و عنوان الگوی چک‌لیست الزامی است.")
        scope = self._validate_scope(allowed_scope)
        cleaned = self._clean_items(items)
        if not cleaned:
            raise ValueError("الگوی چک‌لیست باید حداقل یک بند داشته باشد.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                "INSERT INTO audit_checklist_templates(public_id,code,title,category,description,created_by) VALUES(?,?,?,?,?,?)",
                (str(uuid.uuid4()), code, title, str(category or "عمومی").strip(), str(description or "").strip(), str(created_by or "").strip()),
            )
            template_id = cur.lastrowid
            version_cur = conn.execute("""
                INSERT INTO audit_checklist_template_versions
                (public_id,template_id,version_no,status,title,category,description,allowed_scope,created_by)
                VALUES(?,?,1,'پیش‌نویس',?,?,?,?,?)
            """, (str(uuid.uuid4()), template_id, title, str(category or "عمومی").strip(), str(description or "").strip(), scope, str(created_by or "").strip()))
            version_id = version_cur.lastrowid
            self._replace_items(conn, version_id, cleaned)
            conn.execute("INSERT INTO audit_checklist_template_history(template_id,version_id,action,details,actor) VALUES(?,?,?,?,?)",
                         (template_id, version_id, "CREATE_DRAFT", "ایجاد الگوی جدید در وضعیت پیش‌نویس", str(created_by or "").strip()))
            return {"template_id": template_id, "version_id": version_id, "version_no": 1}

    @staticmethod
    def _replace_items(conn, version_id, items):
        conn.execute("DELETE FROM audit_checklist_template_items WHERE version_id=?", (version_id,))
        for idx, item in enumerate(items, 1):
            conn.execute("""INSERT INTO audit_checklist_template_items
                (version_id,item_no,question_text,is_required,guidance) VALUES(?,?,?,?,?)""",
                (version_id, idx, item["question_text"], int(item["is_required"]), item["guidance"]))

    def update_draft_version(self, version_id, title=None, category=None, description=None, allowed_scope=None, items=None, actor=""):
        current = self.get_version(version_id)
        if not current:
            raise ValueError("نسخه الگو یافت نشد.")
        if current["status"] != "پیش‌نویس":
            raise ValueError("نسخه منتشرشده قابل ویرایش نیست؛ برای اصلاح باید نسخه جدید بسازید.")
        new_title = str(title if title is not None else current["title"]).strip()
        if not new_title:
            raise ValueError("عنوان الگو الزامی است.")
        new_category = str(category if category is not None else current["category"]).strip() or "عمومی"
        new_description = str(description if description is not None else current["description"]).strip()
        new_scope = self._validate_scope(allowed_scope if allowed_scope is not None else current["allowed_scope"])
        cleaned = self._clean_items(items if items is not None else current["items"])
        if not cleaned:
            raise ValueError("الگو باید حداقل یک بند داشته باشد.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("""UPDATE audit_checklist_template_versions SET title=?,category=?,description=?,allowed_scope=? WHERE id=? AND status='پیش‌نویس'""",
                         (new_title, new_category, new_description, new_scope, version_id))
            conn.execute("UPDATE audit_checklist_templates SET title=?,category=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                         (new_title, new_category, new_description, current["template_id"]))
            self._replace_items(conn, version_id, cleaned)
            conn.execute("INSERT INTO audit_checklist_template_history(template_id,version_id,action,details,actor) VALUES(?,?,?,?,?)",
                         (current["template_id"], version_id, "UPDATE_DRAFT", "اصلاح محتوای نسخه پیش‌نویس", str(actor or "").strip()))
        return self.get_version(version_id)

    def create_new_version(self, template_id, actor=""):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            template = conn.execute("SELECT * FROM audit_checklist_templates WHERE id=?", (template_id,)).fetchone()
            if not template:
                raise ValueError("الگوی چک‌لیست یافت نشد.")
            latest = conn.execute("SELECT * FROM audit_checklist_template_versions WHERE template_id=? ORDER BY version_no DESC LIMIT 1", (template_id,)).fetchone()
            if latest and latest["status"] == "پیش‌نویس":
                raise ValueError("برای این الگو یک نسخه پیش‌نویس وجود دارد؛ ابتدا آن را منتشر یا تعیین تکلیف کنید.")
            version_no = (latest["version_no"] if latest else 0) + 1
            cur = conn.execute("""INSERT INTO audit_checklist_template_versions
                (public_id,template_id,version_no,status,title,category,description,allowed_scope,created_by)
                VALUES(?,?,?,'پیش‌نویس',?,?,?,?,?)""",
                (str(uuid.uuid4()), template_id, version_no, latest["title"], latest["category"], latest["description"], latest["allowed_scope"], str(actor or "").strip()))
            version_id = cur.lastrowid
            if latest:
                conn.execute("""INSERT INTO audit_checklist_template_items(version_id,item_no,question_text,is_required,guidance)
                    SELECT ?,item_no,question_text,is_required,guidance FROM audit_checklist_template_items WHERE version_id=? ORDER BY item_no""",
                    (version_id, latest["id"]))
            conn.execute("INSERT INTO audit_checklist_template_history(template_id,version_id,action,details,actor) VALUES(?,?,?,?,?)",
                         (template_id, version_id, "CREATE_VERSION", f"ایجاد نسخه پیش‌نویس {version_no}", str(actor or "").strip()))
            return {"template_id": template_id, "version_id": version_id, "version_no": version_no}

    def publish_version(self, version_id, actor=""):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM audit_checklist_template_versions WHERE id=?", (version_id,)).fetchone()
            if not row:
                raise ValueError("نسخه الگو یافت نشد.")
            if row["status"] != "پیش‌نویس":
                raise ValueError("فقط نسخه پیش‌نویس قابل انتشار است.")
            count = conn.execute("SELECT COUNT(*) FROM audit_checklist_template_items WHERE version_id=?", (version_id,)).fetchone()[0]
            if count == 0:
                raise ValueError("نسخه بدون بند قابل انتشار نیست.")
            conn.execute("UPDATE audit_checklist_template_versions SET status='منتشرشده',published_at=CURRENT_TIMESTAMP WHERE id=?", (version_id,))
            conn.execute("UPDATE audit_checklist_templates SET title=?,category=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                         (row["title"], row["category"], row["description"], row["template_id"]))
            conn.execute("INSERT INTO audit_checklist_template_history(template_id,version_id,action,details,actor) VALUES(?,?,?,?,?)",
                         (row["template_id"], version_id, "PUBLISH_VERSION", f"انتشار نسخه {row['version_no']}", str(actor or "").strip()))
        return self.get_version(version_id)

    def set_active(self, template_id, is_active, actor=""):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT id FROM audit_checklist_templates WHERE id=?", (template_id,)).fetchone()
            if not row:
                raise ValueError("الگوی چک‌لیست یافت نشد.")
            conn.execute("UPDATE audit_checklist_templates SET is_active=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (int(bool(is_active)), template_id))
            conn.execute("INSERT INTO audit_checklist_template_history(template_id,action,details,actor) VALUES(?,?,?,?)",
                         (template_id, "SET_ACTIVE", "فعال" if is_active else "غیرفعال", str(actor or "").strip()))
            return True

    def history(self, template_id, limit=100):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(x) for x in conn.execute("SELECT * FROM audit_checklist_template_history WHERE template_id=? ORDER BY id DESC LIMIT ?", (template_id, max(1, int(limit)))).fetchall()]
