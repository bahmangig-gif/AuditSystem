"""Integrated, project-scoped risk assessment and response planning.

Scores are deterministic products of auditor-entered likelihood and impact.
Residual likelihood/impact are assessed explicitly by the auditor; the service
never infers control effectiveness or automatically reduces inherent risk.
"""
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH


class IntegratedRiskService:
    ASSERTIONS = {
        "وقوع", "کامل بودن", "دقت", "برش زمانی", "طبقه‌بندی",
        "حقوق و تعهدات", "ارزش‌گذاری", "ارائه و افشا",
    }
    STRATEGIES = {"اجتناب", "کاهش", "انتقال", "پذیرش"}

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    @staticmethod
    def _level(score):
        score = int(score)
        if score >= 16:
            return "بحرانی"
        if score >= 10:
            return "زیاد"
        if score >= 5:
            return "متوسط"
        return "کم"

    @staticmethod
    def _rating(value, label):
        try:
            value = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label} باید عددی بین ۱ تا ۵ باشد.")
        if not 1 <= value <= 5:
            raise ValueError(f"{label} باید بین ۱ تا ۵ باشد.")
        return value

    @staticmethod
    def _project_risk(conn, project_id, risk_id):
        if not project_id or not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise ValueError("پرونده حسابرسی معتبر نیست.")
        if not risk_id or not conn.execute("SELECT 1 FROM risks WHERE id=? AND project_id=?", (risk_id, project_id)).fetchone():
            raise ValueError("ریسک انتخاب‌شده متعلق به این پرونده نیست.")

    def assess_risk(self, project_id, risk_id, inherent_likelihood, inherent_impact,
                    residual_likelihood, residual_impact, *, control_summary="",
                    rationale="", response_strategy="کاهش", response_plan="",
                    owner="", due_date="", assessor="", risk_level="سطح ادعا",
                    financial_statement_effect="", significant_risk=False,
                    significant_risk_rationale=""):
        il = self._rating(inherent_likelihood, "احتمال ذاتی")
        ii = self._rating(inherent_impact, "اثر ذاتی")
        rl = self._rating(residual_likelihood, "احتمال باقیمانده")
        ri = self._rating(residual_impact, "اثر باقیمانده")
        if response_strategy not in self.STRATEGIES:
            raise ValueError("راهبرد پاسخ به ریسک معتبر نیست.")
        if risk_level not in {"سطح صورت‌های مالی", "سطح ادعا", "هر دو سطح"}:
            raise ValueError("سطح خطر انتخاب‌شده معتبر نیست.")
        if significant_risk and not str(significant_risk_rationale or "").strip():
            raise ValueError("برای خطر عمده، مستند قضاوت حسابرس الزامی است.")
        if not str(rationale or "").strip():
            raise ValueError("مبنای ارزیابی و قضاوت حسابرس الزامی است.")
        inherent, residual = il * ii, rl * ri
        with connect(self.db_path) as c:
            self._project_risk(c, project_id, risk_id)
            c.execute("""INSERT INTO risk_assessments
                (project_id,risk_id,inherent_likelihood,inherent_impact,inherent_score,
                 residual_likelihood,residual_impact,residual_score,control_summary,rationale,
                 response_strategy,response_plan,owner,due_date,assessor,risk_level,
                 financial_statement_effect,significant_risk,significant_risk_rationale,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
                ON CONFLICT(project_id,risk_id) DO UPDATE SET
                 inherent_likelihood=excluded.inherent_likelihood,inherent_impact=excluded.inherent_impact,
                 inherent_score=excluded.inherent_score,residual_likelihood=excluded.residual_likelihood,
                 residual_impact=excluded.residual_impact,residual_score=excluded.residual_score,
                 control_summary=excluded.control_summary,rationale=excluded.rationale,
                 response_strategy=excluded.response_strategy,response_plan=excluded.response_plan,
                 owner=excluded.owner,due_date=excluded.due_date,assessor=excluded.assessor,
                 risk_level=excluded.risk_level,financial_statement_effect=excluded.financial_statement_effect,
                 significant_risk=excluded.significant_risk,
                 significant_risk_rationale=excluded.significant_risk_rationale,
                 updated_at=CURRENT_TIMESTAMP""",
                (project_id,risk_id,il,ii,inherent,rl,ri,residual,str(control_summary or "").strip(),
                 str(rationale).strip(),response_strategy,str(response_plan or "").strip(),
                 str(owner or "").strip(),str(due_date or "").strip(),str(assessor or "").strip(),
                 risk_level,str(financial_statement_effect or "").strip(),int(bool(significant_risk)),
                 str(significant_risk_rationale or "").strip()))
            row = c.execute("SELECT id FROM risk_assessments WHERE project_id=? AND risk_id=?", (project_id,risk_id)).fetchone()
            self._history(c, project_id, risk_id, "ASSESSMENT_SAVED", f"ذاتی: {inherent}؛ باقیمانده: {residual}")
            return row[0]

    def map_account(self, project_id, risk_id, account_name, account_code=""):
        account_name = str(account_name or "").strip()
        account_code = str(account_code or "").strip()
        if not account_name:
            raise ValueError("نام حساب الزامی است.")
        with connect(self.db_path) as c:
            self._project_risk(c, project_id, risk_id)
            c.execute("INSERT OR IGNORE INTO risk_account_mappings(project_id,risk_id,account_code,account_name) VALUES(?,?,?,?)",
                      (project_id,risk_id,account_code,account_name))
            row = c.execute("SELECT id FROM risk_account_mappings WHERE project_id=? AND risk_id=? AND account_code=? AND account_name=?",
                            (project_id,risk_id,account_code,account_name)).fetchone()
            self._history(c, project_id, risk_id, "ACCOUNT_MAPPED", f"{account_code} {account_name}".strip())
            return row[0]

    def map_assertion(self, project_id, risk_id, assertion, rationale=""):
        if assertion not in self.ASSERTIONS:
            raise ValueError("ادعای صورت مالی معتبر نیست.")
        with connect(self.db_path) as c:
            self._project_risk(c, project_id, risk_id)
            c.execute("INSERT OR IGNORE INTO risk_assertion_mappings(project_id,risk_id,assertion,rationale) VALUES(?,?,?,?)",
                      (project_id,risk_id,assertion,str(rationale or "").strip()))
            row = c.execute("SELECT id FROM risk_assertion_mappings WHERE project_id=? AND risk_id=? AND assertion=?",
                            (project_id,risk_id,assertion)).fetchone()
            self._history(c, project_id, risk_id, "ASSERTION_MAPPED", assertion)
            return row[0]

    def list_risks(self, project_id):
        with connect(self.db_path) as c:
            if not project_id or not c.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise ValueError("پرونده حسابرسی معتبر نیست.")
            rows = c.execute("""SELECT r.id risk_id,r.title,r.score legacy_score,r.control_desc,
                a.id assessment_id,a.inherent_likelihood,a.inherent_impact,a.inherent_score,
                a.residual_likelihood,a.residual_impact,a.residual_score,a.control_summary,
                a.rationale,a.response_strategy,a.response_plan,a.owner,a.due_date,a.assessor,
                a.risk_level,a.financial_statement_effect,a.significant_risk,a.significant_risk_rationale,
                a.updated_at
                FROM risks r LEFT JOIN risk_assessments a
                ON a.project_id=r.project_id AND a.risk_id=r.id
                WHERE r.project_id=? ORDER BY COALESCE(a.residual_score,r.score,0) DESC,r.id""", (project_id,)).fetchall()
            names = [x[0] for x in c.execute("SELECT r.id risk_id,r.title,r.score legacy_score,r.control_desc,a.id assessment_id,a.inherent_likelihood,a.inherent_impact,a.inherent_score,a.residual_likelihood,a.residual_impact,a.residual_score,a.control_summary,a.rationale,a.response_strategy,a.response_plan,a.owner,a.due_date,a.assessor,a.risk_level,a.financial_statement_effect,a.significant_risk,a.significant_risk_rationale,a.updated_at FROM risks r LEFT JOIN risk_assessments a ON a.project_id=r.project_id AND a.risk_id=r.id WHERE 0").description]
            result=[]
            for row in rows:
                item=dict(zip(names,row))
                item["inherent_level"] = self._level(item["inherent_score"]) if item["inherent_score"] is not None else None
                item["residual_level"] = self._level(item["residual_score"]) if item["residual_score"] is not None else None
                item["accounts"] = [dict(zip(("account_code","account_name"),x)) for x in c.execute("SELECT account_code,account_name FROM risk_account_mappings WHERE project_id=? AND risk_id=? ORDER BY id",(project_id,item["risk_id"]))]
                item["assertions"] = [x[0] for x in c.execute("SELECT assertion FROM risk_assertion_mappings WHERE project_id=? AND risk_id=? ORDER BY id",(project_id,item["risk_id"]))]
                result.append(item)
            return result

    def risk_report(self, project_id):
        rows = self.list_risks(project_id)
        return {
            "project_id": project_id,
            "summary": {
                "risk_count": len(rows),
                "assessed_count": sum(r["assessment_id"] is not None for r in rows),
                "unassessed_count": sum(r["assessment_id"] is None for r in rows),
                "high_or_critical_residual": sum(r["residual_score"] is not None and r["residual_score"] >= 10 for r in rows),
                "unmapped_accounts": sum(not r["accounts"] for r in rows),
                "unmapped_assertions": sum(not r["assertions"] for r in rows),
            },
            "risks": rows,
        }


    def get_integrated_risk_for_planning(self, project_id):
        """Return project-scoped account risk aggregates for A-3/A-4 display.

        Scores remain on their native 1..25 scale. The planning workpapers
        display them as source indicators and do not silently replace the
        separately calculated six-factor IRB values.
        """
        with connect(self.db_path) as conn:
            if not project_id or not conn.execute(
                "SELECT 1 FROM projects WHERE id=?", (project_id,)
            ).fetchone():
                raise ValueError("پرونده حسابرسی معتبر نیست.")
            rows = conn.execute(
                """SELECT m.account_code, m.account_name,
                          AVG(a.inherent_score) AS avg_inherent,
                          AVG(a.residual_score) AS avg_residual,
                          COUNT(DISTINCT r.id) AS risk_count
                   FROM risk_account_mappings m
                   JOIN risks r ON r.id=m.risk_id AND r.project_id=m.project_id
                   LEFT JOIN risk_assessments a
                     ON a.project_id=r.project_id AND a.risk_id=r.id
                   WHERE m.project_id=?
                   GROUP BY m.account_code, m.account_name
                   ORDER BY m.account_code, m.account_name""",
                (project_id,),
            ).fetchall()
        return [dict(zip(("account_code", "account_name", "avg_inherent",
                          "avg_residual", "risk_count"), row)) for row in rows]

    def create_audit_test_from_risk(self, project_id, risk_id, *, test_type="ماهوی"):
        """Atomically create/reuse a risk-linked audit program and its test."""
        import json
        if test_type not in {"کنترلی", "ماهوی", "تحلیلی"}:
            raise ValueError("نوع آزمون معتبر نیست.")
        with connect(self.db_path) as conn:
            self._project_risk(conn, project_id, risk_id)
            risk = conn.execute(
                """SELECT r.title, r.control_desc, a.residual_score, a.rationale,
                          a.response_plan, a.control_summary, a.response_strategy
                   FROM risks r LEFT JOIN risk_assessments a
                     ON a.project_id=r.project_id AND a.risk_id=r.id
                   WHERE r.project_id=? AND r.id=?""",
                (project_id, risk_id),
            ).fetchone()
            title, control_desc, residual, rationale, response_plan, control_summary, strategy = risk
            program = conn.execute(
                "SELECT id FROM audit_programs WHERE project_id=? AND risk_id=? ORDER BY id DESC LIMIT 1",
                (project_id, risk_id),
            ).fetchone()
            account_names = [r[0] for r in conn.execute(
                "SELECT account_name FROM risk_account_mappings WHERE project_id=? AND risk_id=? ORDER BY account_name",
                (project_id, risk_id),
            ).fetchall()]
            assertions = [r[0] for r in conn.execute(
                "SELECT assertion FROM risk_assertion_mappings WHERE project_id=? AND risk_id=? ORDER BY assertion",
                (project_id, risk_id),
            ).fetchall()]
            program_title = f"برنامه رسیدگی به ریسک: {title}"
            objective = str(response_plan or rationale or f"رسیدگی به ریسک {title}").strip()
            if program:
                program_id = program[0]
            else:
                cur = conn.execute(
                    """INSERT INTO audit_programs
                       (project_id,title,audit_area,objective,risk_id,status,notes,created_at,updated_at)
                       VALUES(?,?,?,?,?,'برنامه‌ریزی‌شده',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                    (project_id, program_title, "، ".join(account_names), objective, risk_id,
                     f"ایجاد از مرکز ریسک؛ راهبرد پاسخ: {strategy or 'تعیین‌نشده'}"),
                )
                program_id = cur.lastrowid
                self._history(conn, project_id, risk_id, "AUDIT_PROGRAM_CREATED",
                              f"program_id={program_id}")

            test_title = f"آزمون رسیدگی به ریسک: {title}"
            existing = conn.execute(
                "SELECT id FROM audit_tests WHERE project_id=? AND program_id=? AND title=? ORDER BY id DESC LIMIT 1",
                (project_id, program_id, test_title),
            ).fetchone()
            if existing:
                return {"program_id": program_id, "test_id": existing[0], "created": False,
                        "risk_id": risk_id, "title": test_title}

            procedure = "\n".join(part for part in [
                f"هدف رسیدگی: {objective}",
                f"کنترل‌های موجود: {control_summary or control_desc or 'ثبت نشده'}",
                f"راهبرد پاسخ: {strategy or 'تعیین نشده'}",
                f"امتیاز ریسک باقیمانده: {residual if residual is not None else 'ارزیابی نشده'}",
            ] if part)
            expected_evidence = str(control_summary or control_desc or "مدارک پشتیبان مرتبط با ریسک و اجرای روش رسیدگی")
            cur = conn.execute(
                """INSERT INTO audit_tests
                   (project_id,program_id,title,test_type,procedure,population_description,
                    population_size,sample_size,sampling_method,status,template_objective,
                    template_assertions,expected_evidence,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,0,0,'تصادفی ساده','جدید',?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                (project_id, program_id, test_title, test_type, procedure,
                 f"جامعه مرتبط با ریسک: {title}", objective,
                 json.dumps(assertions, ensure_ascii=False), expected_evidence),
            )
            test_id = cur.lastrowid
            self._history(conn, project_id, risk_id, "AUDIT_TEST_CREATED",
                          f"test_id={test_id}; program_id={program_id}")
            return {"program_id": program_id, "test_id": test_id, "created": True,
                    "risk_id": risk_id, "title": test_title}

    def get_traceability_integrity(self, project_id, threshold=12):
        """Find high residual risks that have no linked audit test/workpaper."""
        with connect(self.db_path) as conn:
            if not project_id or not conn.execute(
                "SELECT 1 FROM projects WHERE id=?", (project_id,)
            ).fetchone():
                raise ValueError("پرونده حسابرسی معتبر نیست.")
            rows = conn.execute(
                """SELECT r.id AS risk_id, r.title, a.residual_score,
                          COUNT(DISTINCT p.id) AS program_count,
                          COUNT(DISTINCT t.id) AS test_count,
                          COUNT(DISTINCT CASE WHEN p.workpaper_id IS NOT NULL THEN p.id END) AS program_workpaper_count,
                          COUNT(DISTINCT CASE WHEN t.workpaper_id IS NOT NULL THEN t.id END) AS test_workpaper_count
                   FROM risks r
                   JOIN risk_assessments a ON a.project_id=r.project_id AND a.risk_id=r.id
                   LEFT JOIN audit_programs p ON p.project_id=r.project_id AND p.risk_id=r.id
                   LEFT JOIN audit_tests t ON t.project_id=p.project_id AND t.program_id=p.id
                   WHERE r.project_id=? AND a.residual_score>?
                   GROUP BY r.id, r.title, a.residual_score
                   ORDER BY a.residual_score DESC, r.id""",
                (project_id, int(threshold)),
            ).fetchall()
        risks = []
        for row in rows:
            item = dict(zip(("risk_id", "title", "residual_score", "program_count",
                             "test_count", "program_workpaper_count", "test_workpaper_count"), row))
            item["issues"] = []
            if not item["program_count"]:
                item["issues"].append("بدون برنامه حسابرسی")
            if not item["test_count"]:
                item["issues"].append("بدون آزمون حسابرسی")
            if item["test_count"] and not (item["program_workpaper_count"] or item["test_workpaper_count"]):
                item["issues"].append("بدون اتصال به کاربرگ")
            risks.append(item)
        return {"project_id": project_id, "threshold_exclusive": int(threshold),
                "checked_count": len(risks),
                "issues_count": sum(bool(item["issues"]) for item in risks),
                "risks": risks}

    def _history(self, conn, project_id, risk_id, event_type, detail):
        conn.execute("INSERT INTO integrated_risk_history(project_id,risk_id,event_type,detail) VALUES(?,?,?,?)",
                     (project_id,risk_id,event_type,str(detail or "")))
