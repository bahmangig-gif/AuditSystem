"""Closure-related assessment gates for corrective actions and approvals."""
import os
import tempfile
import unittest

from database.connection import connect
from database.migrations import ensure_schema
from services.engagement_assessment_service import EngagementAssessmentService


class EngagementAssessmentClosureGateTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ensure_schema(self.db)
        with connect(self.db) as conn:
            self.project_id = conn.execute(
                "INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده ارزیابی", "۱۴۰۵")
            ).lastrowid
            self.finding_id = conn.execute(
                "INSERT INTO findings(project_id,title,status,finding_type) VALUES(?,?,?,?)",
                (self.project_id, "یافته کنترل", "باز", "کنترل داخلی"),
            ).lastrowid
        self.service = EngagementAssessmentService(self.db)

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)

    def test_pending_corrective_action_is_reported(self):
        with connect(self.db) as conn:
            conn.execute(
                "INSERT INTO corrective_actions(project_id,finding_id,title,owner,due_date,status) VALUES(?,?,?,?,?,?)",
                (self.project_id, self.finding_id, "اصلاح فرآیند", "مدیر واحد", "۱۴۰۵/۱۲/۲۹", "در حال اجرا"),
            )
        result = self.service.build(self.project_id)
        issue_codes = {item["code"] for item in result["issues"]}
        self.assertIn("CORRECTIVE_ACTIONS_PENDING", issue_codes)
        self.assertEqual(result["counts"]["corrective_actions_pending"], 1)

    def test_pending_approval_is_reported(self):
        with connect(self.db) as conn:
            ids = [
                conn.execute(
                    "INSERT INTO team_members(project_id,full_name,role) VALUES(?,?,?)",
                    (self.project_id, name, role),
                ).lastrowid
                for name, role in (("تهیه‌کننده", "حسابرس"), ("سرپرست", "سرپرست حسابرسی"),
                                   ("مدیر", "مدیر حسابرسی"), ("کیفیت", "مسئول کنترل کیفیت"))
            ]
            conn.execute(
                "INSERT INTO approval_requests(project_id,entity_type,entity_id,snapshot_hash,submitted_by_member_id,supervisor_member_id,manager_member_id,quality_member_id,current_stage,status) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (self.project_id, "audit_test", 1, "hash", ids[0], ids[1], ids[2], ids[3], "supervisor", "pending_supervisor"),
            )
        result = self.service.build(self.project_id)
        issue_codes = {item["code"] for item in result["issues"]}
        self.assertIn("APPROVALS_PENDING", issue_codes)
        self.assertEqual(result["counts"]["approvals_pending"], 1)


if __name__ == "__main__":
    unittest.main()
