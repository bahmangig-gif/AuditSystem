import os
import tempfile
import unittest

from database.connection import connect
from database.migrations import ensure_schema
from services.planning_integration_service import PlanningIntegrationService


class PlanningIntegrationServiceTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix='.db')
        os.close(handle)
        ensure_schema(self.db_path)
        with connect(self.db_path) as conn:
            self.project_id = conn.execute(
                "INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده آزمون", "1405")
            ).lastrowid
            self.other_project_id = conn.execute(
                "INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده دیگر", "1405")
            ).lastrowid
            self.risk_id = conn.execute(
                "INSERT INTO risks(project_id,title,score) VALUES(?,?,?)",
                (self.project_id, "ریسک آزمون", 12),
            ).lastrowid
            self.foreign_risk_id = conn.execute(
                "INSERT INTO risks(project_id,title,score) VALUES(?,?,?)",
                (self.other_project_id, "ریسک پرونده دیگر", 8),
            ).lastrowid
            self.control_id = conn.execute(
                "INSERT INTO internal_controls(project_id,title,control_type,method) VALUES(?,?,?,?)",
                (self.project_id, "کنترل آزمون", "پیشگیرانه", "دستی"),
            ).lastrowid
            self.program_id = conn.execute(
                "INSERT INTO audit_programs(project_id,title) VALUES(?,?)",
                (self.project_id, "برنامه آزمون"),
            ).lastrowid
            self.test_id = conn.execute(
                "INSERT INTO audit_tests(project_id,program_id,title) VALUES(?,?,?)",
                (self.project_id, self.program_id, "آزمون محتوا"),
            ).lastrowid
        self.service = PlanningIntegrationService(self.db_path)

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_create_and_list_all_relationship_types(self):
        self.service.link_control_to_risk(self.project_id, self.control_id, self.risk_id, "مبنای ارتباط")
        self.service.link_program_to_risk(self.project_id, self.program_id, self.risk_id)
        self.service.link_test_to_risk(self.project_id, self.test_id, self.risk_id)
        self.service.link_test_to_control(self.project_id, self.test_id, self.control_id)
        self.assertEqual(len(self.service.list_links(self.project_id, "control_risk")), 1)
        self.assertEqual(len(self.service.list_links(self.project_id, "program_risk")), 1)
        self.assertEqual(len(self.service.list_links(self.project_id, "test_risk")), 1)
        self.assertEqual(len(self.service.list_links(self.project_id, "test_control")), 1)

    def test_cross_project_link_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.link_control_to_risk(self.project_id, self.control_id, self.foreign_risk_id)

    def test_duplicate_link_is_idempotent(self):
        first = self.service.link_control_to_risk(self.project_id, self.control_id, self.risk_id)
        second = self.service.link_control_to_risk(self.project_id, self.control_id, self.risk_id)
        self.assertEqual(first, second)
        self.assertEqual(len(self.service.list_links(self.project_id, "control_risk")), 1)

    def test_unlink_is_project_scoped(self):
        link_id = self.service.link_program_to_risk(self.project_id, self.program_id, self.risk_id)
        self.assertFalse(self.service.unlink("program_risk", self.other_project_id, link_id))
        self.assertTrue(self.service.unlink("program_risk", self.project_id, link_id))

    def test_snapshot_reports_missing_program_coverage(self):
        with connect(self.db_path) as conn:
            conn.execute("INSERT INTO risks(project_id,title,score) VALUES(?,?,?)",
                         (self.project_id, "ریسک بدون برنامه", 7))
        snapshot = self.service.planning_snapshot(self.project_id)
        self.assertEqual(snapshot["risks"], 2)
        self.assertEqual(snapshot["risks_without_program"], 2)
        self.assertEqual(snapshot["unassessed_risks"], 2)


if __name__ == "__main__":
    unittest.main()
