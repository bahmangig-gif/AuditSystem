import tempfile
import unittest
from pathlib import Path

from database.connection import connect
from database.schema import initialize
from services.planning_center_service import (
    PlanningCenterService, STAGE_WORKPAPER_SECTIONS, STATUSES,
)


class PlanningStagesFiveToEightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.temp.name) / "planning_test.db")
        with connect(self.db) as conn:
            initialize(conn)
            conn.execute("INSERT INTO projects(name, period) VALUES(?, ?)", ("پرونده آزمایشی", "1405"))
        self.service = PlanningCenterService(self.db)
        self.project_id = 1

    def tearDown(self):
        self.temp.cleanup()

    def test_all_later_stages_have_real_workpaper_sections(self):
        for stage in (5, 6, 7, 8):
            self.assertTrue(STAGE_WORKPAPER_SECTIONS.get(stage), f"stage {stage} has no sections")
            self.assertGreaterEqual(len(STAGE_WORKPAPER_SECTIONS[stage]), 2)

    def test_stage_workpapers_save_load_and_history(self):
        samples = {
            5: ("control_environment", {"governance_control": "کمیته حسابرسی", "control_inventory_refs": "کنترل-۱"}),
            6: ("overall_strategy", {"scope": "تمام شعب", "approach": "ترکیبی"}),
            7: ("audit_programs", {"risk_program_links": "ریسک ۱ ← برنامه ۱", "procedures": "رسیدگی به اسناد"}),
            8: ("review_approval", {"approval_decision": "تأیید مشروط", "approval_rationale": "یک مورد باز"}),
        }
        for stage, (section, payload) in samples.items():
            saved = self.service.save_workpaper(self.project_id, stage, section, payload, "آزمون")
            self.assertEqual(saved["payload"], payload)
            history = self.service.workpaper_history(self.project_id, stage, section)
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["new_payload"], payload)

    def test_stage_status_is_persisted_separately(self):
        result = self.service.save_stage(self.project_id, 7, "آماده بازبینی", "برنامه‌ها تکمیل شد", "آزمون")
        self.assertEqual(result["status"], "آماده بازبینی")
        self.assertEqual(self.service.list_stages(self.project_id)[6]["notes"], "برنامه‌ها تکمیل شد")

    def test_unknown_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            self.service.save_workpaper(self.project_id, 5, "control_environment", {"unknown": "x"})


if __name__ == "__main__":
    unittest.main()
