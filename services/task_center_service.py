"""Read-only task and personal work center assembled from existing audit records."""
from datetime import date

from core.text_normalization import normalize_persian_text


class TaskCenterService:
    """Build a unified, non-mutating queue from supported existing tables.

    Personal assignment is intentionally conservative: an item is shown as
    belonging to a member only when the database contains a member-id link.
    Free-text department/owner labels are never guessed to be user identities.
    """

    TARGETS = {
        "اقدام اصلاحی": "یافته‌ها و اقدامات اصلاحی",
        "درخواست مدرک": "اسناد و درخواست مدارک",
        "تأییدیه": "مرکز تأییدها",
        "کاربرگ": "کاربرگ‌ها",
    }

    @staticmethod
    def _tables(conn):
        return {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}

    @staticmethod
    def _columns(conn, table):
        return {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}

    @classmethod
    def snapshot(cls, conn, project_id=None, today=None, member_id=None, mine_only=False):
        today = today or date.today().isoformat()
        tables = cls._tables(conn)
        tasks = []

        def add(category, entity_id, title, status, owner="", due_date="", project="",
                assignee_id=None, action_required=False, returned=False):
            status_text = str(status or "نامشخص").strip()
            due = str(due_date or "").strip()
            closed = normalize_persian_text(status_text) in {
                "بسته", "مختومه", "رفع شده", "تکمیل شده", "انجام شده", "completed", "closed", "done",
                "تأیید نهایی مدیر", "نهایی و تأیید", "approved", "complete", "completed", "archived",
            }
            overdue = bool(due and due[:10] < today and not closed)
            mine = bool(member_id is not None and assignee_id is not None
                        and str(assignee_id) == str(member_id))
            if mine_only and not mine:
                return
            tasks.append({
                "category": category, "id": entity_id, "title": str(title or "بدون عنوان"),
                "status": status_text, "owner": str(owner or "تعیین نشده"),
                "due_date": due, "project": str(project or ""),
                "overdue": overdue, "priority": "متأخر" if overdue else "عادی",
                "assignee_id": assignee_id, "is_mine": mine,
                "action_required": bool(action_required), "returned": bool(returned),
                "target_workspace": cls.TARGETS.get(category, "داشبورد"),
            })

        def scoped_rows(table, select_sql, project_col="project_id"):
            cols = cls._columns(conn, table)
            if project_id is not None and project_col in cols:
                return conn.execute(select_sql + f' WHERE "{project_col}"=?', (project_id,)).fetchall()
            if project_id is not None:
                return []
            return conn.execute(select_sql).fetchall()

        if "corrective_actions" in tables:
            c = cls._columns(conn, "corrective_actions")
            if {"id", "title", "status", "due_date"}.issubset(c):
                owner = "owner" if "owner" in c else "''"
                assignee = next((name for name in ("assigned_member_id", "owner_member_id", "assigned_to_member_id") if name in c), None)
                assignee_sql = f'"{assignee}"' if assignee else "NULL"
                rows = scoped_rows("corrective_actions", f"SELECT id,title,status,{owner},due_date,{assignee_sql} FROM corrective_actions")
                for r in rows:
                    add("اقدام اصلاحی", r[0], r[1], r[2], r[3], r[4], assignee_id=r[5])

        if "document_requests" in tables:
            c = cls._columns(conn, "document_requests")
            if {"id", "title", "status", "due_date"}.issubset(c):
                owner = "requested_from" if "requested_from" in c else "''"
                assignee = next((name for name in ("assigned_member_id", "requested_from_member_id") if name in c), None)
                assignee_sql = f'"{assignee}"' if assignee else "NULL"
                rows = scoped_rows("document_requests", f"SELECT id,title,status,{owner},due_date,{assignee_sql} FROM document_requests")
                for r in rows:
                    add("درخواست مدرک", r[0], r[1], r[2], r[3], r[4], assignee_id=r[5])

        if "approval_requests" in tables:
            c = cls._columns(conn, "approval_requests")
            required = {"id", "entity_type", "entity_id", "status", "current_stage"}
            if required.issubset(c):
                extra = [name for name in ("supervisor_member_id", "manager_member_id", "quality_member_id", "submitted_by_member_id") if name in c]
                select = "SELECT id,entity_type,entity_id,status,current_stage" + ("," + ",".join(f'"{n}"' for n in extra) if extra else "") + " FROM approval_requests"
                rows = scoped_rows("approval_requests", select)
                for r in rows:
                    status = str(r[3] or "")
                    if status.lower() in {"complete", "completed", "approved", "returned_final", "archived"}:
                        continue
                    values = dict(zip(extra, r[5:]))
                    stage_field = {"supervisor": "supervisor_member_id", "manager": "manager_member_id", "quality": "quality_member_id"}.get(str(r[4]))
                    expected_status = {"supervisor": "pending_supervisor", "manager": "pending_manager", "quality": "pending_quality"}.get(str(r[4]))
                    returned = status.lower() == "returned"
                    # A reviewer assignment is valid only when both the stage and
                    # status agree with the approval workflow's inbox contract.
                    assignee = (values.get("submitted_by_member_id") if returned else
                                (values.get(stage_field) if status.lower() == expected_status and stage_field else None))
                    title = f"{r[1]} #{r[2]}"
                    add("تأییدیه", r[0], title, f"{status} / {r[4]}", "ارسال‌کننده" if returned else str(r[4]),
                        assignee_id=assignee, action_required=assignee is not None, returned=returned)

        if "workpapers" in tables:
            c = cls._columns(conn, "workpapers")
            if {"id", "title", "status"}.issubset(c):
                owner = "assigned_member_id" if "assigned_member_id" in c else "''"
                rows = scoped_rows("workpapers", f"SELECT id,title,status,{owner} FROM workpapers")
                pending = {"پیش نویس", "در انتظار بررسی مدیر", "آماده بررسی سرپرست", "نیازمند اصلاح", "در انتظار بررسی"}
                for r in rows:
                    normalized = normalize_persian_text(r[2])
                    if normalized in pending:
                        returned = normalized == normalize_persian_text("نیازمند اصلاح")
                        add("کاربرگ", r[0], r[1], r[2], r[3], assignee_id=r[3],
                            action_required=True, returned=returned)

        priority = {"متأخر": 0, "عادی": 1}
        tasks.sort(key=lambda t: (priority[t["priority"]], not t["action_required"],
                                  t["due_date"] or "9999-99-99", t["category"], t["title"]))
        return {
            "tasks": tasks, "total": len(tasks),
            "overdue": sum(1 for t in tasks if t["overdue"]),
            "my_total": sum(1 for t in tasks if t["is_mine"]),
            "action_required": sum(1 for t in tasks if t["action_required"]),
            "returned": sum(1 for t in tasks if t["returned"]),
            "by_category": {name: sum(1 for t in tasks if t["category"] == name)
                            for name in sorted({t["category"] for t in tasks})},
        }
