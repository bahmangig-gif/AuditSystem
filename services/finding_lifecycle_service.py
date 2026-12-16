"""Single, project-scoped closure path for all audit findings.

A finding can only be marked as resolved through this service. The service
requires closure rationale and supporting evidence; internal-control findings
also require every corrective action to have successful, evidenced follow-up.
"""
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH


class FindingLifecycleService:
    CLOSED_STATUS = "رفع‌شده"
    OPEN_STATUSES = {"باز", "در حال رسیدگی", "در انتظار پیگیری"}

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    AUTHORIZED_REOPEN_ROLES = {"مدیر حسابرسی", "مسئول کنترل کیفیت"}

    def close_finding(self, project_id, finding_id, reviewer, comment):
        reviewer = str(reviewer or "").strip()
        comment = str(comment or "").strip()
        if not project_id or not finding_id:
            raise ValueError("پرونده و شناسه یافته باید مشخص باشند.")
        if not reviewer:
            raise ValueError("نام مسئول بستن یافته الزامی است.")
        if not comment:
            raise ValueError("دلیل و توضیح بستن یافته الزامی است.")

        with connect(self.db_path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            project = conn.execute(
                "SELECT 1 FROM projects WHERE id=?", (project_id,)
            ).fetchone()
            if not project:
                raise ValueError("پرونده حسابرسی معتبر نیست.")
            finding = conn.execute(
                "SELECT status, COALESCE(finding_type,'') FROM findings "
                "WHERE id=? AND project_id=?", (finding_id, project_id)
            ).fetchone()
            if not finding:
                raise ValueError("یافته در این پرونده یافت نشد.")
            if finding[0] == self.CLOSED_STATUS:
                raise ValueError("این یافته قبلاً رفع‌شده ثبت شده است.")
            if finding[0] not in self.OPEN_STATUSES:
                raise ValueError("وضعیت فعلی یافته اجازه بستن آن را نمی‌دهد.")

            if finding[1] == "کنترل داخلی":
                actions = conn.execute(
                    "SELECT status, closure_evidence, followup_result "
                    "FROM corrective_actions WHERE project_id=? AND finding_id=?",
                    (project_id, finding_id),
                ).fetchall()
                if not actions or any(
                    row[0] != "تأییدشده" or not str(row[1] or "").strip()
                    or row[2] != "موفق" for row in actions
                ):
                    raise ValueError(
                        "بستن یافته کنترل داخلی مستلزم ثبت حداقل یک اقدام اصلاحی و "
                        "تأیید همه اقدامات با مستند رفع و نتیجه پیگیری موفق است."
                    )
            else:
                evidence_count = conn.execute(
                    "SELECT COUNT(*) FROM finding_evidence WHERE project_id=? AND finding_id=?",
                    (project_id, finding_id),
                ).fetchone()[0]
                if evidence_count < 1:
                    raise ValueError(
                        "برای بستن یافته، ابتدا حداقل یک مستند پشتیبان در بخش مستندات یافته ثبت کنید."
                    )

            conn.execute(
                "UPDATE findings SET status=? WHERE id=? AND project_id=?",
                (self.CLOSED_STATUS, finding_id, project_id),
            )
            conn.execute(
                "INSERT INTO internal_control_history "
                "(project_id,entity_type,entity_id,event_type,detail) "
                "VALUES(?,?,?,?,?)",
                (project_id, "finding", finding_id, "CLOSED", f"مسئول: {reviewer}; توضیح: {comment}"),
            )
            return True

    def reopen_finding(self, project_id, finding_id, actor_member_id, reason):
        """Reopen a resolved finding through an authorized, auditable path."""
        reason = str(reason or "").strip()
        if not project_id or not finding_id or not actor_member_id:
            raise ValueError("پرونده، یافته و عضو بازگشاکننده باید مشخص باشند.")
        if not reason:
            raise ValueError("دلیل بازگشایی یافته الزامی است.")
        from core.text_normalization import normalize_persian_text
        with connect(self.db_path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            member = conn.execute(
                "SELECT full_name,role,is_active FROM team_members WHERE id=? AND project_id=?",
                (actor_member_id, project_id),
            ).fetchone()
            if not member or not member[2]:
                raise ValueError("عضو فعال و مجاز در این پرونده یافت نشد.")
            allowed = {normalize_persian_text(x) for x in self.AUTHORIZED_REOPEN_ROLES}
            if normalize_persian_text(member[1]) not in allowed:
                raise ValueError("بازگشایی یافته فقط با نقش مدیر حسابرسی یا مسئول کنترل کیفیت مجاز است.")
            finding = conn.execute(
                "SELECT status FROM findings WHERE id=? AND project_id=?",
                (finding_id, project_id),
            ).fetchone()
            if not finding:
                raise ValueError("یافته در این پرونده یافت نشد.")
            if finding[0] != self.CLOSED_STATUS:
                raise ValueError("فقط یافته رفع‌شده قابل بازگشایی است.")
            conn.execute(
                "UPDATE findings SET status='در حال رسیدگی' WHERE id=? AND project_id=?",
                (finding_id, project_id),
            )
            conn.execute(
                "INSERT INTO internal_control_history(project_id,entity_type,entity_id,event_type,detail) VALUES(?,?,?,?,?)",
                (project_id, "finding", finding_id, "REOPENED",
                 f"مسئول: {member[0]} (عضو #{actor_member_id}); دلیل: {reason}"),
            )
            return True
