"""Read-only, data-driven guidance for the audit engagement lifecycle.

The service deliberately reports recorded evidence and actionable gaps rather
than inventing a completion percentage for work that the schema cannot prove.
"""


class AuditWorkflowGuidanceService:
    CLOSED_APPROVAL_STATUSES = {
        "complete", "completed", "approved", "returned_final", "archived",
        "تکمیل شده", "تأیید نهایی", "تایید نهایی", "مختومه",
    }

    @staticmethod
    def _tables(conn):
        return {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}

    @staticmethod
    def _columns(conn, table):
        return {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}

    @classmethod
    def _count(cls, conn, tables, table, project_id, where="", params=()):
        if table not in tables:
            return 0
        columns = cls._columns(conn, table)
        if "project_id" not in columns:
            return 0
        sql = f'SELECT COUNT(*) FROM "{table}" WHERE project_id=?'
        if where:
            sql += f" AND ({where})"
        return int(conn.execute(sql, (project_id, *params)).fetchone()[0])

    @classmethod
    def snapshot(cls, conn, project_id=None, active_member_id=None):
        tables = cls._tables(conn)
        project_exists = False
        if project_id is not None and "projects" in tables:
            project_exists = conn.execute(
                "SELECT 1 FROM projects WHERE id=?", (project_id,)
            ).fetchone() is not None

        active_members = (
            cls._count(conn, tables, "team_members", project_id, "is_active=1")
            if project_exists and "team_members" in tables
            and "is_active" in cls._columns(conn, "team_members") else 0
        )
        selected_member = False
        if project_exists and active_member_id is not None and "team_members" in tables:
            member_columns = cls._columns(conn, "team_members")
            if {"id", "project_id", "is_active"}.issubset(member_columns):
                selected_member = conn.execute(
                    "SELECT 1 FROM team_members WHERE id=? AND project_id=? AND is_active=1",
                    (active_member_id, project_id),
                ).fetchone() is not None
        risks = cls._count(conn, tables, "risks", project_id) if project_exists else 0
        programs = cls._count(conn, tables, "audit_programs", project_id) if project_exists else 0
        tests = cls._count(conn, tables, "audit_tests", project_id) if project_exists else 0
        findings = cls._count(conn, tables, "findings", project_id) if project_exists else 0

        tests_with_conclusion = 0
        if project_exists and "audit_tests" in tables and "conclusion" in cls._columns(conn, "audit_tests"):
            tests_with_conclusion = cls._count(
                conn, tables, "audit_tests", project_id,
                "TRIM(COALESCE(conclusion, '')) <> ''"
            )

        approval_total = cls._count(conn, tables, "approval_requests", project_id) if project_exists else 0
        approval_open = 0
        if project_exists and approval_total and "status" in cls._columns(conn, "approval_requests"):
            rows = conn.execute(
                "SELECT status FROM approval_requests WHERE project_id=?", (project_id,)
            ).fetchall()
            approval_open = sum(
                1 for row in rows
                if str(row[0] or "").strip().lower() not in cls.CLOSED_APPROVAL_STATUSES
            )

        steps = [
            {
                "key": "mission", "title": "پرونده و تیم", "target": "مدیریت پرونده‌ها",
                "ready": bool(project_exists and active_members and selected_member),
                "status": ("نیازمند انتخاب پرونده" if not project_exists else
                           ("نیازمند تعیین عضو فعال" if not active_members else
                            ("عضو فعال انتخاب نشده" if not selected_member else "آماده"))),
                "detail": ("ابتدا پرونده را انتخاب کنید." if not project_exists else
                           ("برای این پرونده عضو فعالی ثبت نشده است." if not active_members else
                            (f"پرونده دارای {active_members} عضو فعال است؛ عضو جاری را از نوار بالای برنامه انتخاب کنید." if not selected_member else "پرونده و عضو جاری انتخاب شده‌اند."))),
                "action": "انتخاب پرونده و تکمیل تیم",
            },
            {
                "key": "risk", "title": "شناخت و ریسک", "target": "ریسک‌ها",
                "ready": risks > 0, "status": "ثبت شده" if risks else "شروع نشده",
                "detail": f"{risks} ریسک در پرونده ثبت شده است." if risks else "هنوز ریسکی برای این پرونده ثبت نشده است.",
                "action": "ثبت و ارزیابی ریسک‌ها",
            },
            {
                "key": "planning", "title": "برنامه‌ریزی حسابرسی", "target": "مرکز برنامه‌ریزی حسابرسی",
                "ready": programs > 0, "status": "ثبت شده" if programs else "شروع نشده",
                "detail": f"{programs} برنامه حسابرسی ثبت شده است." if programs else "برنامه حسابرسی هنوز ثبت نشده است.",
                "action": "تدوین برنامه حسابرسی",
            },
            {
                "key": "execution", "title": "اجرای آزمون‌ها", "target": "اجرای یکپارچه حسابرسی",
                "ready": tests > 0, "status": "آغاز شده" if tests else "شروع نشده",
                "detail": f"{tests} آزمون ثبت شده است؛ {tests_with_conclusion} آزمون دارای نتیجه مکتوب است." if tests else "هنوز آزمونی برای این پرونده ثبت نشده است.",
                "action": "ایجاد و اجرای آزمون‌ها",
            },
            {
                "key": "results", "title": "نتایج و یافته‌ها", "target": "یافته‌ها و اقدامات اصلاحی",
                "ready": bool(tests and tests_with_conclusion == tests),
                "status": "نتایج ثبت شده" if tests and tests_with_conclusion == tests else ("نیازمند نتیجه‌گیری" if tests else "در انتظار اجرای آزمون"),
                "detail": (f"نتیجه {tests_with_conclusion} آزمون از {tests} آزمون ثبت شده است؛ {findings} یافته نیز ثبت شده است." if tests else "پس از اجرای آزمون‌ها، نتیجه‌گیری و وجود یا نبود یافته را ثبت کنید."),
                "action": "ثبت نتیجه آزمون‌ها و یافته‌ها",
            },
            {
                "key": "review", "title": "بازبینی و تأیید", "target": "مرکز تأییدها",
                "ready": bool(approval_total and approval_open == 0),
                "status": ("تأییدها تکمیل شده" if approval_total and approval_open == 0 else (f"{approval_open} مورد در انتظار اقدام" if approval_total else "در انتظار ارسال برای تأیید")),
                "detail": (f"{approval_total} درخواست تأیید ثبت شده و {approval_open} مورد باز است." if approval_total else "هنوز درخواست تأییدی برای این پرونده ثبت نشده است."),
                "action": "ارسال پرونده برای بازبینی و تأیید",
            },
        ]

        next_step = next((s for s in steps if not s["ready"]), None)
        completed = sum(1 for s in steps if s["ready"])
        return {
            "project_id": project_id if project_exists else None,
            "project_exists": project_exists,
            "steps": steps,
            "next_step": next_step,
            "ready_steps": completed,
            "total_steps": len(steps),
            "summary": (f"گام بعدی: {next_step['action']}" if next_step else "همه شاخص‌های قابل‌تشخیص این مسیر ثبت شده‌اند؛ کنترل نهایی پرونده را انجام دهید."),
        }
