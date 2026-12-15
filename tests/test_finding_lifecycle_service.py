"""Regression tests for the centralized, evidence-backed finding closure path."""
import os
import tempfile
import unittest
from pathlib import Path

from database.connection import connect
from database.migrations import ensure_schema
from repositories.finding_repository import FindingRepository
from services.finding_lifecycle_service import FindingLifecycleService


class FindingLifecycleServiceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ensure_schema(self.db)
        with connect(self.db) as conn:
            self.project_id = conn.execute(
                "INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده تست", "۱۴۰۵")
            ).lastrowid
            self.finding_id = conn.execute(
                "INSERT INTO findings(project_id,title,status,finding_type) VALUES(?,?,?,?)",
                (self.project_id, "یافته ماهوی", "باز", "ماهوی"),
            ).lastrowid
        self.evidence = tempfile.NamedTemporaryFile(delete=False, suffix=".txt")
        self.evidence.write(b"audit evidence")
        self.evidence.close()
        with connect(self.db) as conn:
            conn.execute(
                "INSERT INTO finding_evidence(project_id,finding_id,file_path,description) VALUES(?,?,?,?)",
                (self.project_id, self.finding_id, self.evidence.name, "مستند آزمون"),
            )
        self.service = FindingLifecycleService(self.db)

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)
        if os.path.exists(self.evidence.name):
            os.remove(self.evidence.name)

    def test_closure_requires_reviewer_and_comment(self):
        with self.assertRaisesRegex(ValueError, "نام مسئول"):
            self.service.close_finding(self.project_id, self.finding_id, "", "توضیح")
        with self.assertRaisesRegex(ValueError, "توضیح بستن"):
            self.service.close_finding(self.project_id, self.finding_id, "بازبین", "")

    def test_closure_requires_evidence(self):
        with connect(self.db) as conn:
            conn.execute("DELETE FROM finding_evidence WHERE finding_id=?", (self.finding_id,))
        with self.assertRaisesRegex(ValueError, "مستند پشتیبان"):
            self.service.close_finding(self.project_id, self.finding_id, "بازبین", "رفع شد")

    def test_successful_closure_records_history(self):
        self.assertTrue(
            self.service.close_finding(self.project_id, self.finding_id, "بازبین", "اصلاح و مستند شد")
        )
        with connect(self.db) as conn:
            status = conn.execute("SELECT status FROM findings WHERE id=?", (self.finding_id,)).fetchone()[0]
            history = conn.execute(
                "SELECT event_type,detail FROM internal_control_history WHERE entity_type='finding' AND entity_id=?",
                (self.finding_id,),
            ).fetchone()
        self.assertEqual(status, "رفع‌شده")
        self.assertEqual(history[0], "CLOSED")
        self.assertIn("بازبین", history[1])

    def test_control_finding_requires_successful_corrective_action(self):
        with connect(self.db) as conn:
            conn.execute("UPDATE findings SET finding_type='کنترل داخلی' WHERE id=?", (self.finding_id,))
        with self.assertRaisesRegex(ValueError, "اقدام اصلاحی"):
            self.service.close_finding(self.project_id, self.finding_id, "بازبین", "رفع شد")

    def test_control_finding_closes_after_all_actions_have_successful_followup(self):
        with connect(self.db) as conn:
            conn.execute("UPDATE findings SET finding_type='کنترل داخلی' WHERE id=?", (self.finding_id,))
            conn.execute(
                "INSERT INTO corrective_actions(project_id,finding_id,title,owner,due_date,status,closure_evidence,followup_result) VALUES(?,?,?,?,?,?,?,?)",
                (self.project_id, self.finding_id, "اصلاح کنترل", "مدیر واحد", "۱۴۰۵/۱۲/۲۹", "تأییدشده", "گزارش آزمون پیگیری", "موفق"),
            )
        self.assertTrue(
            self.service.close_finding(self.project_id, self.finding_id, "بازبین", "اقدام اصلاحی اثربخش بود")
        )

    def test_repository_cannot_bypass_lifecycle(self):
        with self.assertRaisesRegex(ValueError, "بستن مستقیم"):
            FindingRepository().close(self.project_id, self.finding_id)


if __name__ == "__main__":
    unittest.main()
