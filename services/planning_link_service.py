"""Link rows of the A/C planning workpapers to the main risk and control records."""
from database.connection import connect
from database.migrations import ensure_schema
from services.internal_control_service import InternalControlService

TABLES = {"risk": "risks", "control": "internal_controls"}
ACCOUNT_REFS = ("A-3", "A-4")  # the same account on either sheet is one risk


def normalize(text):
    text = str(text or "").replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    return " ".join(text.casefold().split())


class PlanningLinkService:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        ensure_schema(self.db_path)
        with connect(self.db_path) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS planning_record_links (
                project_id INTEGER NOT NULL, source TEXT NOT NULL, row_key TEXT NOT NULL,
                record_type TEXT NOT NULL, record_id INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, source, row_key, record_type))""")
            # A deleted record must never leave a link that a reused id could inherit.
            for kind, table in TABLES.items():
                c.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_planning_link_{kind}
                    AFTER DELETE ON {table} BEGIN
                    DELETE FROM planning_record_links
                    WHERE record_type='{kind}' AND record_id=OLD.id; END""")

    @staticmethod
    def _key(ref, row_text):
        key = normalize(row_text)
        if not key:
            raise ValueError("ردیف انتخاب‌شده شرحی ندارد.")
        return ("account" if ref in ACCOUNT_REFS else str(ref)), key

    def linked(self, project_id, ref, row_text, kind):
        source, key = self._key(ref, row_text)
        with connect(self.db_path) as c:
            row = c.execute(
                f"""SELECT r.id, r.title FROM planning_record_links l
                    JOIN {TABLES[kind]} r ON r.id=l.record_id AND r.project_id=l.project_id
                    WHERE l.project_id=? AND l.source=? AND l.row_key=? AND l.record_type=?""",
                (project_id, source, key, kind)).fetchone()
        return (row[0], row[1]) if row else None

    def records(self, project_id, kind):
        extra = " AND archived_at IS NULL" if kind == "control" else ""
        with connect(self.db_path) as c:
            return [(r[0], r[1]) for r in c.execute(
                f"SELECT id, title FROM {TABLES[kind]} WHERE project_id=?{extra} ORDER BY id",
                (project_id,)).fetchall()]

    def _save_link(self, project_id, ref, row_text, kind, record_id):
        source, key = self._key(ref, row_text)
        with connect(self.db_path) as c:
            c.execute("""INSERT OR REPLACE INTO planning_record_links
                (project_id, source, row_key, record_type, record_id) VALUES (?,?,?,?,?)""",
                      (project_id, source, key, kind, record_id))

    def _existing(self, project_id, ref, row_text, kind, title, record_id):
        """Return the id to reuse, or None when a new record is needed."""
        current = self.linked(project_id, ref, row_text, kind)
        if current:
            return current[0]
        items = self.records(project_id, kind)
        if record_id is None:
            record_id = next((i for i, t in items if normalize(t) == normalize(title)), None)
            if record_id is None:
                return None
        elif record_id not in [i for i, _ in items]:
            raise ValueError("رکورد انتخاب‌شده متعلق به این پرونده نیست.")
        self._save_link(project_id, ref, row_text, kind, record_id)
        return record_id

    def register_risk(self, project_id, ref, row_text, title="", score=None,
                      control_desc="", risk_id=None):
        """Return (risk_id, created)."""
        self._require_project(project_id)
        title = str(title or "").strip()
        found = self._existing(project_id, ref, row_text, "risk", title, risk_id)
        if found is not None:
            return found, False
        if not title:
            raise ValueError("عنوان ریسک الزامی است.")
        try:
            score = int(str(score).strip())
        except ValueError:
            raise ValueError("امتیاز ریسک باید عدد صحیح ۱ تا ۲۵ باشد.")
        if not 1 <= score <= 25:
            raise ValueError("امتیاز ریسک باید بین ۱ تا ۲۵ باشد.")
        self._key(ref, row_text)
        with connect(self.db_path) as c:
            new_id = c.execute(
                "INSERT INTO risks(project_id,title,score,control_desc) VALUES(?,?,?,?)",
                (project_id, title, score, str(control_desc or "").strip())).lastrowid
        self._save_link(project_id, ref, row_text, "risk", new_id)
        return new_id, True

    def register_control(self, project_id, ref, row_text, title="", risk_id=None,
                         control_id=None):
        """Return (control_id, created)."""
        self._require_project(project_id)
        title = str(title or "").strip()
        found = self._existing(project_id, ref, row_text, "control", title, control_id)
        if found is not None:
            return found, False
        if risk_id is None:
            raise ValueError("برای کنترل جدید، ریسک مرتبط را انتخاب کنید.")
        self._key(ref, row_text)
        new_id = InternalControlService(self.db_path).create_control(
            project_id, title, risk_id=risk_id, criteria=f"منبع: کاربرگ {ref}")
        self._save_link(project_id, ref, row_text, "control", new_id)
        return new_id, True

    def _require_project(self, project_id):
        with connect(self.db_path) as c:
            if not project_id or not c.execute(
                    "SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise ValueError("ابتدا یک پرونده حسابرسی معتبر انتخاب کنید.")
