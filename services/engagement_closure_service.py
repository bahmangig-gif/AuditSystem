"""Controlled final closure and reopening of an audit engagement."""
from pathlib import Path

from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH
from core.text_normalization import normalize_persian_text
from services.engagement_assessment_service import EngagementAssessmentService


class EngagementClosureService:
    AUTHORIZED_ROLES = {"مدیر حسابرسی", "مسئول کنترل کیفیت"}
    BLOCKING_ISSUES = {
        "RISKS_WITHOUT_WORKPAPERS",
        "WORKPAPERS_NOT_FINAL",
        "TESTS_NOT_FINAL",
        "OPEN_FINDINGS",
        "CORRECTIVE_ACTIONS_PENDING",
        "APPROVALS_PENDING",
        "SAMPLE_EXCEPTIONS_WITHOUT_EVIDENCE",
        "UNCORRECTED_MISSTATEMENTS",
        "MISSTATEMENTS_OVERALL_MATERIALITY",
        "MISSTATEMENTS_OVER_PERFORMANCE",
        "TRIVIAL_THRESHOLD_ITEMS",
        "OPEN_DOCUMENT_REQUESTS",
    }

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)
        self.assessment = EngagementAssessmentService(self.db_path)

    def _authorized_member(self, conn, project_id, member_id):
        row = conn.execute(
            "SELECT full_name,role,is_active FROM team_members WHERE id=? AND project_id=?",
            (member_id, project_id),
        ).fetchone()
        if not row or not row[2]:
            raise ValueError("عضو فعال و مجاز در این پرونده یافت نشد.")
        if normalize_persian_text(row[1]) not in {
            normalize_persian_text(role) for role in self.AUTHORIZED_ROLES
        }:
            raise ValueError("بستن یا بازگشایی نهایی پرونده فقط با نقش مدیر حسابرسی یا مسئول کنترل کیفیت مجاز است.")
        return row[0]

    def assess(self, project_id):
        result = self.assessment.build(project_id)
        blockers = [
            issue for issue in result["issues"]
            if issue["code"] in self.BLOCKING_ISSUES
        ]
        with connect(self.db_path) as conn:
            active = conn.execute(
                "SELECT id FROM engagement_closures WHERE project_id=? AND status='بسته'",
                (project_id,),
            ).fetchone()
        if active:
            blockers.append({
                "code": "ALREADY_CLOSED", "severity": "بحرانی",
                "title": "پرونده قبلاً بسته شده است",
                "detail": "برای تغییر اطلاعات ابتدا باید پرونده با مجوز لازم بازگشایی شود.",
                "references": [active[0]],
            })
        return {
            "project": result["project"],
            "allowed": not blockers,
            "blockers": blockers,
            "assessment": result,
        }

    def close_project(self, project_id, actor_member_id, report_path, comment):
        report_path = str(report_path or "").strip()
        comment = str(comment or "").strip()
        if not report_path or not Path(report_path).expanduser().is_file():
            raise ValueError("فایل گزارش نهایی معتبر و موجود باید انتخاب شود.")
        if not comment:
            raise ValueError("توضیح و مبنای بستن پرونده الزامی است.")

        # Serialize competing close/write operations. Readiness is checked while
        # holding SQLite's reserved write lock, then the status and closure row
        # are committed atomically.
        with connect(self.db_path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            project = conn.execute(
                "SELECT status,archived_at FROM projects WHERE id=?", (project_id,)
            ).fetchone()
            if not project or project[1]:
                raise ValueError("پرونده وجود ندارد یا بایگانی شده است.")
            self._authorized_member(conn, project_id, actor_member_id)
            if conn.execute(
                "SELECT 1 FROM engagement_closures WHERE project_id=? AND status='بسته'",
                (project_id,),
            ).fetchone():
                raise ValueError("پرونده قبلاً بسته شده است؛ برای تغییر اطلاعات ابتدا آن را بازگشایی کنید.")

            readiness = self.assess(project_id)
            if not readiness["allowed"]:
                titles = "، ".join(item["title"] for item in readiness["blockers"])
                raise ValueError("پرونده هنوز شرایط بستن نهایی را ندارد: " + titles)

            actor_name = self._authorized_member(conn, project_id, actor_member_id)
            # Update the project before inserting the active closure row. The
            # database trigger then protects this row and every project record.
            conn.execute(
                "UPDATE projects SET status='بسته',updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (project_id,),
            )
            cur = conn.execute(
                "INSERT INTO engagement_closures "
                "(project_id,report_path,closure_comment,closed_by_member_id,previous_project_status,status) "
                "VALUES(?,?,?,?,?,'بسته')",
                (project_id, str(Path(report_path).expanduser().resolve()), comment,
                 actor_member_id, str(project[0] or "")),
            )
            closure_id = cur.lastrowid
            conn.execute(
                "INSERT INTO engagement_closure_history "
                "(project_id,closure_id,event_type,actor_member_id,details) VALUES(?,?,?,?,?)",
                (project_id, closure_id, "CLOSED", actor_member_id,
                 f"مسئول: {actor_name}; گزارش: {report_path}; توضیح: {comment}"),
            )
            return closure_id

    def reopen_project(self, project_id, actor_member_id, reason):
        reason = str(reason or "").strip()
        if not reason:
            raise ValueError("دلیل بازگشایی پرونده الزامی است.")
        with connect(self.db_path) as conn:
            actor_name = self._authorized_member(conn, project_id, actor_member_id)
            row = conn.execute(
                "SELECT id,previous_project_status FROM engagement_closures "
                "WHERE project_id=? AND status='بسته' ORDER BY id DESC LIMIT 1",
                (project_id,),
            ).fetchone()
            if not row:
                raise ValueError("برای این پرونده بستن نهایی فعالی ثبت نشده است.")
            closure_id, previous_status = row
            conn.execute(
                "UPDATE engagement_closures SET status='بازگشایی‌شده',reopened_by_member_id=?,"
                "reopened_at=CURRENT_TIMESTAMP,reopen_reason=? WHERE id=? AND project_id=?",
                (actor_member_id, reason, closure_id, project_id),
            )
            conn.execute(
                "UPDATE projects SET status=? WHERE id=?",
                (previous_status or "در حال انجام", project_id),
            )
            conn.execute(
                "INSERT INTO engagement_closure_history "
                "(project_id,closure_id,event_type,actor_member_id,details) VALUES(?,?,?,?,?)",
                (project_id, closure_id, "REOPENED", actor_member_id,
                 f"مسئول: {actor_name}; دلیل: {reason}"),
            )
            return True

    def history(self, project_id):
        with connect(self.db_path) as conn:
            return conn.execute(
                "SELECT h.id,h.closure_id,h.event_type,h.actor_member_id,m.full_name,"
                "h.details,h.created_at FROM engagement_closure_history h "
                "LEFT JOIN team_members m ON m.id=h.actor_member_id AND m.project_id=h.project_id "
                "WHERE h.project_id=? ORDER BY h.id", (project_id,),
            ).fetchall()
