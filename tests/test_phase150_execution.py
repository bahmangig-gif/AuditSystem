"""Phase 150 regression tests for project-safe audit execution and sample evidence."""
import os
import tempfile
import unittest
from unittest.mock import patch

from database.connection import connect
from database.migrations import ensure_schema
from repositories.audit_test_repository import AuditTestRepository
from services.audit_test_service import AuditTestService
from services.unified_audit_execution_service import UnifiedAuditExecutionService


class Phase150ExecutionTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ensure_schema(self.db)
        with connect(self.db) as conn:
            self.project = conn.execute(
                "INSERT INTO projects(name, period) VALUES(?, ?)",
                ("پرونده اجرای آزمون", "۱۴۰۵"),
            ).lastrowid
            self.other_project = conn.execute(
                "INSERT INTO projects(name, period) VALUES(?, ?)",
                ("پرونده دیگر", "۱۴۰۵"),
            ).lastrowid
            self.member = conn.execute(
                "INSERT INTO team_members(project_id, full_name, role) VALUES(?,?,?)",
                (self.project, "حسابرس آزمون", "حسابرس"),
            ).lastrowid
            self.program = conn.execute(
                "INSERT INTO audit_programs(project_id, title) VALUES(?,?)",
                (self.project, "رسیدگی به درآمد"),
            ).lastrowid
            self.foreign_program = conn.execute(
                "INSERT INTO audit_programs(project_id, title) VALUES(?,?)",
                (self.other_project, "برنامه پرونده دیگر"),
            ).lastrowid
        self.patch_connect = patch(
            "repositories.audit_test_repository.connect",
            side_effect=lambda: connect(self.db),
        )
        self.patch_connect.start()
        self.addCleanup(self.patch_connect.stop)
        self.repo = AuditTestRepository()
        self.service = AuditTestService(repository=self.repo)

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)

    def _create_test(self):
        return self.service.create_test(
            self.project, self.program, "آزمون نمونه فاکتورهای فروش", 10, 3,
            test_type="ماهوی", procedure="تطبیق فاکتور با اسناد حمل",
        )

    def test_test_must_belong_to_current_project(self):
        with self.assertRaisesRegex(ValueError, "متعلق به این پرونده"):
            self.repo.create_test(
                self.project, self.foreign_program, "آزمون نامعتبر",
                population_size=10, sample_size=2,
            )

    def test_create_test_and_sample_generation_are_in_history(self):
        test_id = self._create_test()
        self.service.generate_samples(self.project, test_id, seed=123, method="تصادفی ساده")
        history = self.service.history(test_id)
        actions = [row["action"] for row in history]
        self.assertIn("ایجاد آزمون", actions)
        self.assertIn("ایجاد نمونه‌ها", actions)
        self.assertEqual(len(self.service.list_samples(test_id)), 3)

    def test_sample_result_persists_document_reference_amount_and_path(self):
        test_id = self._create_test()
        self.service.generate_samples(self.project, test_id, seed=9)
        sample = self.service.list_samples(test_id)[0]
        self.service.record_sample_result(
            sample["id"], "تأیید", document_ref="INV-1405-009",
            description="تطبیق با حواله خروج", amount=1250000,
            evidence_path="C:/Audit/evidence/invoice-009.pdf",
            actor_member_id=self.member, tested_by_member_id=self.member,
        )
        refreshed = self.service.list_samples(test_id)[0]
        self.assertEqual(refreshed["document_ref"], "INV-1405-009")
        self.assertEqual(refreshed["description"], "تطبیق با حواله خروج")
        self.assertEqual(refreshed["amount"], 1250000)
        self.assertEqual(refreshed["evidence_path"], "C:/Audit/evidence/invoice-009.pdf")

    def test_negative_or_non_finite_amounts_are_rejected(self):
        test_id = self._create_test()
        self.service.generate_samples(self.project, test_id, seed=7)
        sample = self.service.list_samples(test_id)[0]
        for invalid in (-1, float("inf"), float("nan"), "not-a-number"):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    self.service.record_sample_result(
                        sample["id"], "تأیید", amount=invalid,
                        actor_member_id=self.member, tested_by_member_id=self.member,
                    )

    def test_sample_selection_cannot_exceed_population_or_duplicate_rows(self):
        test_id = self._create_test()
        with self.assertRaises(ValueError):
            self.repo.create_samples(self.project, test_id, [1, 1, 2])
        with self.assertRaises(ValueError):
            self.repo.create_samples(self.project, test_id, [1, 2, 11])

    def test_central_document_link_counts_as_sample_evidence(self):
        service = UnifiedAuditExecutionService(repository=object())
        data = {
            "project_id": self.project,
            "risks": [{"id": 71, "title": "ریسک درآمد", "score": 16}],
            "programs": [{"id": 81, "title": "برنامه درآمد", "risk_id": 71}],
            "tests": [{
                "id": 91, "title": "آزمون فاکتور", "program_id": 81,
                "template_assertions": '["وقوع"]', "template_objective": "تأیید وقوع درآمد",
                "conclusion": "نتیجه آزمون مناسب است", "workpaper_id": 501,
            }],
            "samples": [{
                "id": 101, "test_id": 91, "sample_no": 1,
                "result": "تأیید", "evidence_path": "",
            }],
            "findings": [], "finding_evidence": [],
            "document_links": [{
                "link_id": 1, "relation_type": "sample", "relation_id": 101,
                "document_id": 201, "document_title": "فاکتور فروش",
            }],
        }
        result = service.build_report(data, mode="financial")
        sample_evidence_gaps = [
            gap for gap in result["gaps"]
            if gap["entity_type"] == "شواهد" and gap["entity_id"] == 101
        ]
        self.assertEqual(sample_evidence_gaps, [])
        self.assertEqual(result["summary"]["evidence_links"], 1)


if __name__ == "__main__":
    unittest.main()
