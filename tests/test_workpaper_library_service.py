import os
import tempfile
import unittest

from database.connection import connect
from database.migrations import ensure_schema
from services.workpaper_library_service import (
    WorkpaperLibraryService, parse_catalog_csv, parse_catalog_json,
)


class WorkpaperLibraryServiceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ensure_schema(self.db)
        with connect(self.db) as conn:
            self.project_id = conn.execute(
                "INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده اول", "1405")
            ).lastrowid
            self.other_project_id = conn.execute(
                "INSERT INTO projects(name,period) VALUES(?,?)", ("پرونده دوم", "1405")
            ).lastrowid
        self.service = WorkpaperLibraryService(self.db)

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)

    def sample(self):
        return [
            {"code":"PAY-001","domain":"حقوق و دستمزد","type":"TOC",
             "title":"آزمون کنترل تأیید لیست حقوق","procedure":"نمونه‌ای از لیست‌ها را بررسی کنید.",
             "assertions":["وقوع","دقت"],"sampling":{"method":"تصادفی","size":25}},
            {"code":"PAY-002","domain":"حقوق و دستمزد","type":"SUBSTANTIVE",
             "title":"آزمون محاسبه حقوق","procedure":"محاسبات را مجدداً انجام دهید.",
             "assertions":["دقت"],"sampling":{"method":"تصادفی","size":30}},
        ]

    def test_import_catalog_is_idempotent_and_records_history(self):
        first = self.service.import_catalog(self.sample(), actor="tester")
        second = self.service.import_catalog(self.sample(), actor="tester")
        self.assertEqual((first["created"], first["updated"]), (2, 0))
        self.assertEqual(second["unchanged"], 2)
        with connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM workpaper_template_catalog").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM workpaper_template_history").fetchone()[0], 2)

    def test_attach_templates_is_project_scoped_and_idempotent(self):
        self.service.import_catalog(self.sample())
        first = self.service.attach_templates(self.project_id, ["PAY-001","PAY-002"])
        second = self.service.attach_templates(self.project_id, ["PAY-001"])
        self.assertEqual(len(first["created_ids"]), 2)
        self.assertEqual(len(second["created_ids"]), 0)
        self.assertEqual(len(second["existing_ids"]), 1)
        self.assertEqual(len(self.service.list_project_workpapers(self.project_id)), 2)
        self.assertEqual(len(self.service.list_project_workpapers(self.other_project_id)), 0)
        with self.assertRaises(ValueError):
            self.service.attach_templates(self.other_project_id, ["UNKNOWN"])

    def test_update_workpaper_persists_content_and_history(self):
        self.service.import_catalog(self.sample())
        workpaper_id = self.service.attach_templates(self.project_id, ["PAY-001"])["created_ids"][0]
        self.service.update_workpaper(self.project_id, workpaper_id, {
            "title":"آزمون کنترل تأیید حقوق",
            "procedure":"بررسی مستندات و امضاها",
            "assertions_json":["وقوع","دقت"],
            "sampling_json":{"method":"قضاوتی","size":10},
            "evidence_notes":"فایل نمونه",
            "management_response":"پاسخ مدیریت",
            "preparer":"حسابرس",
            "reviewer":"سرپرست",
            "conclusion":"مناسب",
            "result":"بدون استثنا",
        })
        row = self.service.list_project_workpapers(self.project_id)[0]
        self.assertEqual(row["title"], "آزمون کنترل تأیید حقوق")
        self.assertEqual(row["preparer"], "حسابرس")
        with connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM project_workpaper_history").fetchone()[0], 2)

    def test_csv_and_json_parsers_accept_export_shapes(self):
        rows = parse_catalog_csv("code,domain,type,title,procedure\nA,فروش,TOC,آزمون کنترل,بررسی\n")
        self.assertEqual(rows[0]["code"], "A")
        rows = parse_catalog_json('{"workpapers":[{"code":"A","title":"آزمون"}]}')
        self.assertEqual(rows[0]["code"], "A")

    def test_history_is_append_only(self):
        self.service.import_catalog(self.sample())
        with connect(self.db) as conn:
            with self.assertRaises(Exception):
                conn.execute("UPDATE workpaper_template_history SET action='X' WHERE id=1")


if __name__ == "__main__":
    unittest.main()
