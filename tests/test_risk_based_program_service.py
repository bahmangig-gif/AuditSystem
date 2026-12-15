import os
import tempfile
import unittest

from database.connection import connect
from database.migrations import ensure_schema
from services.integrated_risk_service import IntegratedRiskService
from services.planning_integration_service import PlanningIntegrationService
from services.risk_based_program_service import RiskBasedProgramService


class RiskBasedProgramServiceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        ensure_schema(self.db)
        with connect(self.db) as c:
            self.project = c.execute("INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده ۱", "۱۴۰۵")).lastrowid
            self.other = c.execute("INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده ۲", "۱۴۰۵")).lastrowid
            self.risk = c.execute("INSERT INTO risks(project_id,title,score) VALUES(?,?,?)", (self.project, "ریسک درآمد", 16)).lastrowid
            self.control = c.execute("INSERT INTO internal_controls(project_id,title,control_type,method) VALUES(?,?,?,?)", (self.project, "کنترل مجوز فروش", "پیشگیرانه", "سیستمی")).lastrowid
        self.risks = IntegratedRiskService(self.db)
        self.links = PlanningIntegrationService(self.db)
        self.service = RiskBasedProgramService(self.db)
        self.risks.assess_risk(self.project, self.risk, 4, 5, 3, 4, rationale="ریسک بااهمیت ناشی از شناخت فرایند فروش", response_plan="رسیدگی به وقوع و برش زمانی درآمد", significant_risk=True, significant_risk_rationale="قضاوت مستند حسابرس")
        self.risks.map_account(self.project, self.risk, "درآمد فروش", "700")
        self.risks.map_assertion(self.project, self.risk, "وقوع")
        self.links.link_control_to_risk(self.project, self.control, self.risk, "کنترل مرتبط با فروش")

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)

    def test_generate_program_and_both_test_types_with_links(self):
        result = self.service.generate_response(self.project, self.risk, include_control_test=True, include_substantive_test=True)
        self.assertTrue(result["created_program"])
        self.assertEqual({x["test_type"] for x in result["tests"]}, {"کنترلی", "ماهوی"})
        self.assertEqual(len(self.links.list_links(self.project, "program_risk")), 1)
        self.assertEqual(len(self.links.list_links(self.project, "test_risk")), 2)
        self.assertEqual(len(self.links.list_links(self.project, "test_control")), 1)
        self.assertEqual(self.service.programs_needing_review(self.project), [])

    def test_generation_is_idempotent(self):
        first = self.service.generate_response(self.project, self.risk)
        second = self.service.generate_response(self.project, self.risk)
        self.assertEqual(first["program_id"], second["program_id"])
        self.assertFalse(second["created_program"])
        self.assertFalse(second["tests"][0]["created"])
        with connect(self.db) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit_programs WHERE project_id=?", (self.project,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit_tests WHERE project_id=?", (self.project,)).fetchone()[0], 1)

    def test_control_test_requires_linked_control(self):
        with connect(self.db) as c:
            c.execute("DELETE FROM control_risk_links WHERE project_id=? AND risk_id=?", (self.project, self.risk))
        with self.assertRaisesRegex(ValueError, "کنترل"):
            self.service.generate_response(self.project, self.risk, include_control_test=True, include_substantive_test=False)

    def test_assessment_change_flags_program_for_review_until_acknowledged(self):
        self.service.generate_response(self.project, self.risk)
        self.risks.assess_risk(self.project, self.risk, 5, 5, 5, 5, rationale="ارزیابی اصلاح‌شده پس از شواهد جدید", response_plan="افزایش دامنه آزمون")
        reviews = self.service.programs_needing_review(self.project)
        self.assertEqual(len(reviews), 1)
        self.service.acknowledge_review(self.project, reviews[0]["program_id"], self.risk)
        self.assertEqual(self.service.programs_needing_review(self.project), [])

    def test_requires_assessment_account_and_assertion(self):
        with connect(self.db) as c:
            other_risk = c.execute("INSERT INTO risks(project_id,title,score) VALUES(?,?,?)", (self.project, "ریسک بدون ارزیابی", 8)).lastrowid
        with self.assertRaisesRegex(ValueError, "ارزیابی"):
            self.service.generate_response(self.project, other_risk)

    def test_cross_project_risk_is_rejected(self):
        with connect(self.db) as c:
            foreign_risk = c.execute("INSERT INTO risks(project_id,title,score) VALUES(?,?,?)", (self.other, "ریسک پرونده دیگر", 10)).lastrowid
        with self.assertRaises(ValueError):
            self.service.generate_response(self.project, foreign_risk)


if __name__ == "__main__":
    unittest.main()
