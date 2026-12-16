"""Read-only portfolio comparison across active audit engagements."""
from database.connection import open_connection


from core.text_normalization import normalize_persian_text
from core.dashboard_metrics import percentage, status_matches


class PortfolioComparisonService:
    CLOSED = {"بسته", "مختومه", "تکمیل شده", "تکمیل‌شده", "نهایی و تأیید", "completed", "closed", "done"}
    HIGH = {"زیاد", "بالا", "critical", "high", "اساسی", "بااهمیت"}

    @staticmethod
    def normalize(value):
        return normalize_persian_text(value)

    @classmethod
    def is_closed(cls, value):
        return status_matches(value, cls.CLOSED)

    @classmethod
    def build(cls, db_path, risk_threshold=15):
        try:
            threshold = int(risk_threshold)
        except (TypeError, ValueError):
            raise ValueError("آستانه ریسک باید عدد صحیح باشد.")
        if not 1 <= threshold <= 25:
            raise ValueError("آستانه ریسک باید بین ۱ تا ۲۵ باشد.")

        conn = open_connection(db_path)
        try:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "projects" not in tables:
                    return []
                project_cols = {r[1] for r in conn.execute("PRAGMA table_info(projects)")}
                required = {"id", "name"}
                if not required.issubset(project_cols):
                    return []
                select_cols = ["id", "name"]
                for col in ("period", "status", "archived_at"):
                    if col in project_cols:
                        select_cols.append(col)
                projects = conn.execute(
                    "SELECT " + ", ".join(select_cols) + " FROM projects ORDER BY name, id"
                ).fetchall()
                rows = []
                for project in projects:
                    item = dict(zip(select_cols, project))
                    if item.get("archived_at"):
                        continue
                    pid = item["id"]
                    counts = {}
                    for table, key in (("risks", "risks"), ("workpapers", "workpapers"),
                                       ("findings", "findings"), ("audit_tests", "tests")):
                        if table not in tables:
                            counts[key] = 0
                            continue
                        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
                        if "project_id" not in cols:
                            counts[key] = 0
                            continue
                        if table == "risks" and "score" in cols:
                            records = conn.execute(f"SELECT score FROM {table} WHERE project_id=?", (pid,)).fetchall()
                            counts[key] = len(records)
                            counts["high_risks"] = sum(1 for r in records if cls._number(r[0]) >= threshold)
                        elif table == "workpapers" and "status" in cols:
                            records = conn.execute(f"SELECT status FROM {table} WHERE project_id=?", (pid,)).fetchall()
                            counts[key] = len(records)
                            counts["completed_workpapers"] = sum(1 for r in records if cls.is_closed(r[0]))
                        elif table == "findings" and "status" in cols:
                            finding_cols = [c for c in ("status", "severity") if c in cols]
                            records = conn.execute(f"SELECT {', '.join(finding_cols)} FROM {table} WHERE project_id=?", (pid,)).fetchall()
                            counts[key] = len(records)
                            counts["open_findings"] = sum(1 for r in records if not cls.is_closed(r[0]))
                            counts["critical_findings"] = sum(1 for r in records if not cls.is_closed(r[0]) and len(r) > 1 and cls.normalize(r[1]) in {cls.normalize(x) for x in cls.HIGH})
                        else:
                            counts[key] = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE project_id=?", (pid,)).fetchone()[0]
                    total_wp = counts.get("workpapers", 0)
                    completed_wp = counts.get("completed_workpapers", 0)
                    counts["completion_percent"] = percentage(completed_wp, total_wp)
                    rows.append({"project_id": pid, "project": item.get("name") or str(pid),
                                 "period": item.get("period", ""), "status": item.get("status", ""), **counts})
                return rows
        finally:
            conn.close()
    @staticmethod
    def _number(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0
