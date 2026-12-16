"""Project-scoped integration bridge for planning, risks, controls and audit tests.

This service only creates/reads/removes explicit relationship rows. It never
copies risk/control definitions and never silently creates operational records.
"""
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH


class PlanningIntegrationService:
    LINK_TABLES = {
        "control_risk": ("control_risk_links", "control_id", "internal_controls", "risk_id", "risks"),
        "program_risk": ("program_risk_links", "program_id", "audit_programs", "risk_id", "risks"),
        "test_risk": ("test_risk_links", "test_id", "audit_tests", "risk_id", "risks"),
        "test_control": ("test_control_links", "test_id", "audit_tests", "control_id", "internal_controls"),
    }

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    @staticmethod
    def _require_project(conn, project_id):
        if not project_id or not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise ValueError("پرونده جاری معتبر نیست یا انتخاب نشده است.")

    def _link(self, kind, project_id, left_id, right_id, rationale="", relationship_type=None):
        if kind not in self.LINK_TABLES:
            raise ValueError("نوع ارتباط معتبر نیست.")
        table, left_col, left_table, right_col, right_table = self.LINK_TABLES[kind]
        if not left_id or not right_id:
            raise ValueError("هر دو رکورد برای ایجاد ارتباط باید انتخاب شوند.")
        with connect(self.db_path) as conn:
            self._require_project(conn, project_id)
            for table_name, record_id in ((left_table, left_id), (right_table, right_id)):
                if not conn.execute(f"SELECT 1 FROM {table_name} WHERE id=? AND project_id=?", (record_id, project_id)).fetchone():
                    raise ValueError("یکی از رکوردهای انتخاب‌شده متعلق به پرونده جاری نیست.")
            cols = ["project_id", left_col, right_col, "rationale"]
            values = [project_id, left_id, right_id, str(rationale or "").strip()]
            if relationship_type is not None:
                cols.insert(3, "relationship_type")
                values.insert(3, str(relationship_type).strip())
            placeholders = ",".join("?" for _ in cols)
            conn.execute(f"INSERT OR IGNORE INTO {table} ({','.join(cols)}) VALUES ({placeholders})", values)
            row = conn.execute(f"SELECT id FROM {table} WHERE project_id=? AND {left_col}=? AND {right_col}=?",
                               (project_id, left_id, right_id)).fetchone()
            return int(row[0])

    def link_control_to_risk(self, project_id, control_id, risk_id, rationale=""):
        return self._link("control_risk", project_id, control_id, risk_id, rationale)

    def link_program_to_risk(self, project_id, program_id, risk_id, rationale=""):
        return self._link("program_risk", project_id, program_id, risk_id, rationale)

    def link_test_to_risk(self, project_id, test_id, risk_id, rationale=""):
        return self._link("test_risk", project_id, test_id, risk_id, rationale)

    def link_test_to_control(self, project_id, test_id, control_id, rationale=""):
        return self._link("test_control", project_id, test_id, control_id, rationale)

    def unlink(self, kind, project_id, link_id):
        if kind not in self.LINK_TABLES:
            raise ValueError("نوع ارتباط معتبر نیست.")
        table = self.LINK_TABLES[kind][0]
        with connect(self.db_path) as conn:
            self._require_project(conn, project_id)
            cur = conn.execute(f"DELETE FROM {table} WHERE id=? AND project_id=?", (link_id, project_id))
            return cur.rowcount == 1

    def list_links(self, project_id, kind):
        if kind not in self.LINK_TABLES:
            raise ValueError("نوع ارتباط معتبر نیست.")
        table, left_col, left_table, right_col, right_table = self.LINK_TABLES[kind]
        with connect(self.db_path) as conn:
            self._require_project(conn, project_id)
            rows = conn.execute(
                f"""SELECT l.id,l.{left_col} left_id,l.{right_col} right_id,
                           a.title left_title,b.title right_title,l.relationship_type,l.rationale,l.created_at
                    FROM {table} l
                    JOIN {left_table} a ON a.id=l.{left_col} AND a.project_id=l.project_id
                    JOIN {right_table} b ON b.id=l.{right_col} AND b.project_id=l.project_id
                    WHERE l.project_id=? ORDER BY l.id""", (project_id,)).fetchall()
            names = ("id", "left_id", "right_id", "left_title", "right_title", "relationship_type", "rationale", "created_at")
            return [dict(zip(names, row)) for row in rows]

    def planning_snapshot(self, project_id):
        """Return a grounded readiness snapshot without changing any record."""
        with connect(self.db_path) as conn:
            self._require_project(conn, project_id)
            counts = {}
            for key, table in (("risks", "risks"), ("assessed_risks", "risk_assessments"),
                               ("controls", "internal_controls"), ("programs", "audit_programs"),
                               ("tests", "audit_tests")):
                sql = f"SELECT COUNT(*) FROM {table} WHERE project_id=?"
                if key == "controls":
                    sql += " AND archived_at IS NULL"
                counts[key] = conn.execute(sql, (project_id,)).fetchone()[0]
            for key, table in (("controls_linked_to_risks", "control_risk_links"),
                               ("programs_linked_to_risks", "program_risk_links"),
                               ("tests_linked_to_risks", "test_risk_links"),
                               ("tests_linked_to_controls", "test_control_links")):
                counts[key] = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE project_id=?", (project_id,)).fetchone()[0]
            counts["unassessed_risks"] = max(0, counts["risks"] - counts["assessed_risks"])
            counts["risks_without_program"] = conn.execute(
                """SELECT COUNT(*) FROM risks r WHERE r.project_id=? AND NOT EXISTS
                   (SELECT 1 FROM program_risk_links l WHERE l.project_id=r.project_id AND l.risk_id=r.id)""", (project_id,)).fetchone()[0]
            return counts
