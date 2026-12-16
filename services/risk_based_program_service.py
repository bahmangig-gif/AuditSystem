"""Risk-to-audit-response planning for a single current audit file.

The service reuses existing risk/program/test records, creates explicit M:N
links, and snapshots the assessed risk inputs used to plan a response. It never
silently rewrites an approved audit program when an assessment later changes.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

from database.connection import connect
from database.migrations import ensure_schema


class RiskBasedProgramService:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        ensure_schema(self.db_path)
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("""CREATE TABLE IF NOT EXISTS audit_program_risk_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                program_id INTEGER NOT NULL,
                risk_id INTEGER NOT NULL,
                assessment_fingerprint TEXT NOT NULL,
                assessment_updated_at TEXT NOT NULL DEFAULT '',
                captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                acknowledged_at TEXT,
                UNIQUE(project_id, program_id, risk_id)
            )""")

    @staticmethod
    def _require_project(conn, project_id):
        if not project_id or not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise ValueError("ابتدا پرونده جاری معتبر را انتخاب کنید.")

    @staticmethod
    def _fingerprint(assessment, accounts, assertions):
        payload = {
            "inherent_score": assessment["inherent_score"],
            "residual_score": assessment["residual_score"],
            "rationale": assessment["rationale"] or "",
            "response_strategy": assessment["response_strategy"] or "",
            "response_plan": assessment["response_plan"] or "",
            "control_summary": assessment["control_summary"] or "",
            "risk_level": assessment["risk_level"] or "",
            "financial_statement_effect": assessment["financial_statement_effect"] or "",
            "significant_risk": int(assessment["significant_risk"] or 0),
            "accounts": accounts,
            "assertions": assertions,
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def list_risk_coverage(self, project_id):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            self._require_project(conn, project_id)
            risks = conn.execute("""SELECT r.id risk_id,r.title,a.id assessment_id,
                a.inherent_score,a.residual_score,a.risk_level,a.significant_risk,a.updated_at assessment_updated_at
                FROM risks r LEFT JOIN risk_assessments a
                  ON a.project_id=r.project_id AND a.risk_id=r.id
                WHERE r.project_id=? ORDER BY COALESCE(a.residual_score,r.score,0) DESC,r.id""", (project_id,)).fetchall()
            output = []
            for row in risks:
                item = dict(row)
                item["accounts"] = [dict(x) for x in conn.execute(
                    "SELECT account_code,account_name FROM risk_account_mappings WHERE project_id=? AND risk_id=? ORDER BY id",
                    (project_id, item["risk_id"]))]
                item["assertions"] = [x[0] for x in conn.execute(
                    "SELECT assertion FROM risk_assertion_mappings WHERE project_id=? AND risk_id=? ORDER BY id",
                    (project_id, item["risk_id"]))]
                item["program_count"] = conn.execute(
                    "SELECT COUNT(*) FROM program_risk_links WHERE project_id=? AND risk_id=?",
                    (project_id, item["risk_id"])).fetchone()[0]
                item["test_count"] = conn.execute(
                    """SELECT COUNT(DISTINCT t.id) FROM audit_tests t JOIN test_risk_links l
                     ON l.project_id=t.project_id AND l.test_id=t.id WHERE t.project_id=? AND l.risk_id=?""",
                    (project_id, item["risk_id"])).fetchone()[0]
                item["control_count"] = conn.execute(
                    "SELECT COUNT(*) FROM control_risk_links WHERE project_id=? AND risk_id=?",
                    (project_id, item["risk_id"])).fetchone()[0]
                item["issues"] = []
                if not item["assessment_id"]:
                    item["issues"].append("ارزیابی نشده")
                else:
                    if not item["accounts"]:
                        item["issues"].append("بدون حساب مرتبط")
                    if not item["assertions"]:
                        item["issues"].append("بدون ادعای مرتبط")
                    if not item["program_count"]:
                        item["issues"].append("بدون برنامه حسابرسی")
                    if not item["test_count"]:
                        item["issues"].append("بدون آزمون حسابرسی")
                output.append(item)
            return output

    def generate_response(self, project_id, risk_id, *, include_control_test=False,
                          include_substantive_test=True, rationale=""):
        if not include_control_test and not include_substantive_test:
            raise ValueError("حداقل یک نوع پاسخ حسابرسی باید انتخاب شود.")
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            self._require_project(conn, project_id)
            risk = conn.execute("""SELECT r.title,a.inherent_score,a.residual_score,a.rationale,
                a.response_strategy,a.response_plan,a.control_summary,a.risk_level,
                a.financial_statement_effect,a.significant_risk,a.updated_at
                FROM risks r JOIN risk_assessments a ON a.project_id=r.project_id AND a.risk_id=r.id
                WHERE r.project_id=? AND r.id=?""", (project_id, risk_id)).fetchone()
            if not risk:
                raise ValueError("برای این ریسک هنوز ارزیابی معتبر ثبت نشده است.")
            assessment = dict(zip(("title", "inherent_score", "residual_score", "rationale",
                "response_strategy", "response_plan", "control_summary", "risk_level",
                "financial_statement_effect", "significant_risk", "updated_at"), risk))
            accounts = [dict(x) for x in conn.execute(
                "SELECT account_code,account_name FROM risk_account_mappings WHERE project_id=? AND risk_id=? ORDER BY id",
                (project_id, risk_id))]
            assertions = [x[0] for x in conn.execute(
                "SELECT assertion FROM risk_assertion_mappings WHERE project_id=? AND risk_id=? ORDER BY id",
                (project_id, risk_id))]
            if not accounts:
                raise ValueError("پیش از طراحی برنامه، حداقل یک حساب یا قلم صورت مالی را به ریسک متصل کنید.")
            if not assertions:
                raise ValueError("پیش از طراحی برنامه، حداقل یک ادعای صورت مالی را به ریسک متصل کنید.")
            controls = [dict(x) for x in conn.execute("""SELECT c.id,c.title FROM internal_controls c
                JOIN control_risk_links l ON l.project_id=c.project_id AND l.control_id=c.id
                WHERE c.project_id=? AND l.risk_id=? AND c.archived_at IS NULL ORDER BY c.id""",
                (project_id, risk_id))]
            if include_control_test and not controls:
                raise ValueError("برای طراحی آزمون کنترل، ابتدا حداقل یک کنترل مرتبط با این ریسک را در مرحله ۵ متصل کنید.")

            existing = conn.execute("""SELECT p.id FROM program_risk_links l
                JOIN audit_programs p ON p.id=l.program_id AND p.project_id=l.project_id
                WHERE l.project_id=? AND l.risk_id=? ORDER BY p.id LIMIT 1""",
                (project_id, risk_id)).fetchone()
            if not existing:
                existing = conn.execute("SELECT id FROM audit_programs WHERE project_id=? AND risk_id=? ORDER BY id LIMIT 1",
                                        (project_id, risk_id)).fetchone()
            if existing:
                program_id = int(existing[0])
            else:
                account_label = "، ".join(x["account_name"] for x in accounts)
                objective = assessment["response_plan"] or assessment["rationale"] or "طراحی پاسخ حسابرسی متناسب با ریسک ارزیابی‌شده"
                cur = conn.execute("""INSERT INTO audit_programs
                    (project_id,title,audit_area,objective,risk_id,status,notes,created_at,updated_at)
                    VALUES(?,?,?,?,?,'برنامه‌ریزی‌شده',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                    (project_id, f"برنامه رسیدگی به ریسک: {assessment['title']}", account_label,
                     objective, risk_id, str(rationale or "ایجاد از مرحله ۷ برنامه‌ریزی").strip()))
                program_id = int(cur.lastrowid)
            conn.execute("""INSERT OR IGNORE INTO program_risk_links
                (project_id,program_id,risk_id,relationship_type,rationale)
                VALUES(?,?,?,'پاسخ می‌دهد',?)""", (project_id, program_id, risk_id, str(rationale or "پاسخ به ریسک ارزیابی‌شده").strip()))

            created_tests = []
            test_specs = []
            if include_control_test:
                test_specs.append(("کنترلی", f"آزمون کنترل ریسک: {assessment['title']}",
                    "ارزیابی طراحی، استقرار و حسب تصمیم حسابرس اثربخشی عملیاتی کنترل‌های مرتبط."))
            if include_substantive_test:
                test_specs.append(("ماهوی", f"آزمون محتوا برای ریسک: {assessment['title']}",
                    "کسب شواهد مستقیم درباره ادعاهای مرتبط با حساب‌ها و افشاهای در معرض خطر."))
            for test_type, test_title, purpose in test_specs:
                found = conn.execute("SELECT id FROM audit_tests WHERE project_id=? AND program_id=? AND title=? AND test_type=? ORDER BY id LIMIT 1",
                                     (project_id, program_id, test_title, test_type)).fetchone()
                if found:
                    test_id = int(found[0]); created = False
                else:
                    procedure = "\n".join([
                        f"ریسک: {assessment['title']}", f"هدف: {purpose}",
                        f"حساب‌ها: {'، '.join(x['account_name'] for x in accounts)}",
                        f"ادعاها: {'، '.join(assertions)}",
                        f"سطح ریسک باقیمانده: {assessment['residual_score']}",
                        f"راهبرد پاسخ: {assessment['response_strategy'] or 'تعیین‌نشده'}",
                        f"مبنای ارزیابی: {assessment['rationale'] or ''}",
                    ])
                    cur = conn.execute("""INSERT INTO audit_tests
                        (project_id,program_id,title,test_type,procedure,population_description,
                         status,template_objective,template_assertions,expected_evidence,created_at,updated_at)
                        VALUES(?,?,?,?,?,?,'جدید',?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                        (project_id, program_id, test_title, test_type, procedure,
                         "جامعه آماری باید توسط حسابرس برای پرونده تعیین شود.", purpose,
                         json.dumps(assertions, ensure_ascii=False),
                         "اسناد و مدارک متناسب با ادعاها؛ تعیین فهرست شواهد در طراحی تفصیلی آزمون"))
                    test_id = int(cur.lastrowid); created = True
                conn.execute("INSERT OR IGNORE INTO test_risk_links(project_id,test_id,risk_id,relationship_type,rationale) VALUES(?,?,?,'آزمون می‌کند',?)",
                             (project_id, test_id, risk_id, rationale or purpose))
                if test_type == "کنترلی":
                    for control in controls:
                        conn.execute("INSERT OR IGNORE INTO test_control_links(project_id,test_id,control_id,relationship_type,rationale) VALUES(?,?,?,'آزمون اثربخشی',?)",
                                     (project_id, test_id, control["id"], "کنترل مرتبط با ریسک"))
                created_tests.append({"test_id": test_id, "test_type": test_type, "created": created})

            fingerprint = self._fingerprint(assessment, accounts, assertions)
            conn.execute("""INSERT INTO audit_program_risk_snapshots
                (project_id,program_id,risk_id,assessment_fingerprint,assessment_updated_at,captured_at,acknowledged_at)
                VALUES(?,?,?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                ON CONFLICT(project_id,program_id,risk_id) DO UPDATE SET
                assessment_fingerprint=excluded.assessment_fingerprint,
                assessment_updated_at=excluded.assessment_updated_at,
                captured_at=CURRENT_TIMESTAMP, acknowledged_at=CURRENT_TIMESTAMP""",
                (project_id, program_id, risk_id, fingerprint, assessment["updated_at"] or ""))
            return {"program_id": program_id, "risk_id": risk_id, "tests": created_tests,
                    "created_program": not bool(existing)}

    def programs_needing_review(self, project_id):
        rows = self.list_risk_coverage(project_id)
        result = []
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            for risk in rows:
                if not risk["assessment_id"] or not risk["program_count"]:
                    continue
                assessment_row = conn.execute("""SELECT inherent_score,residual_score,rationale,
                    response_strategy,response_plan,control_summary,risk_level,financial_statement_effect,
                    significant_risk,updated_at FROM risk_assessments WHERE project_id=? AND risk_id=?""",
                    (project_id, risk["risk_id"])).fetchone()
                assessment = dict(zip(("inherent_score","residual_score","rationale","response_strategy",
                    "response_plan","control_summary","risk_level","financial_statement_effect","significant_risk","updated_at"), assessment_row))
                fingerprint = self._fingerprint(assessment, risk["accounts"], risk["assertions"])
                links = conn.execute("""SELECT p.id,p.title,s.assessment_fingerprint,s.assessment_updated_at
                    FROM program_risk_links l JOIN audit_programs p ON p.id=l.program_id AND p.project_id=l.project_id
                    LEFT JOIN audit_program_risk_snapshots s ON s.project_id=l.project_id
                      AND s.program_id=l.program_id AND s.risk_id=l.risk_id
                    WHERE l.project_id=? AND l.risk_id=?""", (project_id, risk["risk_id"])).fetchall()
                for link in links:
                    if not link[2] or link[2] != fingerprint:
                        result.append({"risk_id": risk["risk_id"], "risk_title": risk["title"],
                            "program_id": link[0], "program_title": link[1],
                            "reason": "ارزیابی ریسک، حساب‌ها یا ادعاهای مرتبط پس از مبنای طراحی برنامه تغییر کرده‌اند؛ بازبینی لازم است."})
        return result

    def acknowledge_review(self, project_id, program_id, risk_id):
        with connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            self._require_project(conn, project_id)
            row = conn.execute("""SELECT a.inherent_score,a.residual_score,a.rationale,a.response_strategy,
                a.response_plan,a.control_summary,a.risk_level,a.financial_statement_effect,a.significant_risk,a.updated_at
                FROM risk_assessments a JOIN risks r ON r.id=a.risk_id AND r.project_id=a.project_id
                WHERE a.project_id=? AND a.risk_id=?""", (project_id, risk_id)).fetchone()
            if not row:
                raise ValueError("ارزیابی ریسک برای بازبینی موجود نیست.")
            accounts = [dict(x) for x in conn.execute("SELECT account_code,account_name FROM risk_account_mappings WHERE project_id=? AND risk_id=? ORDER BY id", (project_id,risk_id))]
            assertions = [x[0] for x in conn.execute("SELECT assertion FROM risk_assertion_mappings WHERE project_id=? AND risk_id=? ORDER BY id", (project_id,risk_id))]
            if not conn.execute("SELECT 1 FROM program_risk_links WHERE project_id=? AND program_id=? AND risk_id=?", (project_id,program_id,risk_id)).fetchone():
                raise ValueError("ارتباط برنامه و ریسک معتبر نیست.")
            assessment = dict(zip(("inherent_score","residual_score","rationale","response_strategy","response_plan","control_summary","risk_level","financial_statement_effect","significant_risk","updated_at"), row))
            conn.execute("""INSERT INTO audit_program_risk_snapshots
                (project_id,program_id,risk_id,assessment_fingerprint,assessment_updated_at,captured_at,acknowledged_at)
                VALUES(?,?,?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                ON CONFLICT(project_id,program_id,risk_id) DO UPDATE SET
                assessment_fingerprint=excluded.assessment_fingerprint,assessment_updated_at=excluded.assessment_updated_at,
                captured_at=CURRENT_TIMESTAMP,acknowledged_at=CURRENT_TIMESTAMP""",
                (project_id,program_id,risk_id,self._fingerprint(assessment,accounts,assertions),assessment["updated_at"] or ""))
            return True
