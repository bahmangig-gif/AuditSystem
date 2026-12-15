"""Final engagement closure and controlled reopening tests."""
import os
import tempfile
import unittest

from database.connection import connect
from database.migrations import ensure_schema
from services.engagement_closure_service import EngagementClosureService


class EngagementClosureServiceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ensure_schema(self.db)
        with connect(self.db) as conn:
            self.project_id = conn.execute(
                "INSERT INTO projects(name,period,status) VALUES(?,?,?)",
                ("پرونده بستن", "۱۴۰۵", "در حال انجام"),
            ).lastrowid
            self.manager_id = conn.execute(
                "INSERT INTO team_members(project_id,full_name,role) VALUES(?,?,?)",
                (self.project_id, "مدیر حسابرسی", "مدیر حسابرسی"),
            ).lastrowid
            self.auditor_id = conn.execute(
                "INSERT INTO team_members(project_id,full_name,role) VALUES(?,?,?)",
                (self.project_id, "حسابرس", "حسابرس"),
            ).lastrowid
        self.report = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        self.report.write(b"test report")
        self.report.close()
        self.service = EngagementClosureService(self.db)

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)
        if os.path.exists(self.report.name):
            os.remove(self.report.name)

    def test_only_authorized_role_can_close(self):
        with self.assertRaisesRegex(ValueError, "فقط با نقش مدیر حسابرسی"):
            self.service.close_project(self.project_id, self.auditor_id, self.report.name, "توضیح")

    def test_open_finding_blocks_closure(self):
        with connect(self.db) as conn:
            conn.execute(
                "INSERT INTO findings(project_id,title,status) VALUES(?,?,?)",
                (self.project_id, "یافته باز", "باز"),
            )
        with self.assertRaisesRegex(ValueError, "شرایط بستن نهایی"):
            self.service.close_project(self.project_id, self.manager_id, self.report.name, "توضیح")

    def test_close_and_reopen_are_recorded(self):
        closure_id = self.service.close_project(
            self.project_id, self.manager_id, self.report.name, "گزارش صادر و رسیدگی تکمیل شد"
        )
        with connect(self.db) as conn:
            status = conn.execute("SELECT status FROM projects WHERE id=?", (self.project_id,)).fetchone()[0]
        self.assertEqual(status, "بسته")
        self.assertTrue(self.service.reopen_project(self.project_id, self.manager_id, "اصلاح اطلاعات پرونده"))
        with connect(self.db) as conn:
            project_status = conn.execute("SELECT status FROM projects WHERE id=?", (self.project_id,)).fetchone()[0]
            closure_status = conn.execute("SELECT status FROM engagement_closures WHERE id=?", (closure_id,)).fetchone()[0]
            history_count = conn.execute("SELECT COUNT(*) FROM engagement_closure_history WHERE closure_id=?", (closure_id,)).fetchone()[0]
        self.assertEqual(project_status, "در حال انجام")
        self.assertEqual(closure_status, "بازگشایی‌شده")
        self.assertEqual(history_count, 2)

    def test_missing_report_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "فایل گزارش نهایی"):
            self.service.close_project(self.project_id, self.manager_id, "missing-report.pdf", "توضیح")


if __name__ == "__main__":
    unittest.main()
