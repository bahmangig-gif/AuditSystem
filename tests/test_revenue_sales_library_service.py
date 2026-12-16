import os
import tempfile
import unittest

from database.connection import connect
from database.migrations import ensure_schema
from services.revenue_sales_library_service import RevenueSalesLibraryService, load_catalog


class RevenueSalesLibraryServiceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ensure_schema(self.db)
        with connect(self.db) as conn:
            self.project_id = conn.execute(
                "INSERT INTO projects(name,period) VALUES(?,?)",
                ("Revenue audit", "2026"),
            ).lastrowid
        self.service = RevenueSalesLibraryService(self.db)

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)

    def test_install_is_idempotent_and_bridges_native_risk_and_checklist_catalogs(self):
        first = self.service.install_catalog()
        second = self.service.install_catalog()
        self.assertTrue(first["created"])
        self.assertFalse(second["created"])
        with connect(self.db) as conn:
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM audit_library_items WHERE package_version_id=?",
                             (first["package_version_id"],)).fetchone()[0],
                sum(len(load_catalog()[key]) for key in ("processes", "risks", "controls", "procedures", "checklists")),
            )
            self.assertGreater(conn.execute("SELECT COUNT(*) FROM risk_catalog WHERE code LIKE 'SAL-R%'").fetchone()[0], 0)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM audit_checklist_templates WHERE code LIKE 'SAL-CL%'"
            ).fetchone()[0], 6)
            self.assertEqual(conn.execute(
                """SELECT COUNT(*) FROM audit_checklist_template_items i
                   JOIN audit_checklist_template_versions v ON v.id=i.version_id
                   JOIN audit_checklist_templates t ON t.id=v.template_id
                   WHERE t.code LIKE 'SAL-CL%'"""
            ).fetchone()[0], 172)

    def test_engagement_snapshot_is_frozen_and_selection_is_respected(self):
        installed = self.service.install_catalog()
        snapshot = self.service.create_engagement_snapshot(
            self.project_id,
            {"risks": ["SAL-R001"], "controls": ["SAL-C001"]},
            created_by="auditor",
        )
        with connect(self.db) as conn:
            row = conn.execute(
                "SELECT snapshot_json,snapshot_hash FROM audit_library_engagement_snapshots WHERE id=?",
                (snapshot["snapshot_id"],),
            ).fetchone()
            self.assertEqual(row[1], snapshot["snapshot_hash"])
            self.assertEqual(len(__import__("json").loads(row[0])["risks"]), 1)
            with self.assertRaises(Exception):
                conn.execute(
                    "UPDATE audit_library_engagement_snapshots SET snapshot_json='{}' WHERE id=?",
                    (snapshot["snapshot_id"],),
                )

    def test_snapshot_requires_existing_project_and_installed_package(self):
        with self.assertRaisesRegex(ValueError, "ابتدا"):
            self.service.create_engagement_snapshot(self.project_id)
        self.service.install_catalog()
        with self.assertRaisesRegex(ValueError, "پرونده"):
            self.service.create_engagement_snapshot(999999)

    def test_selected_risks_and_controls_attach_to_existing_project_centers_idempotently(self):
        self.service.install_catalog()
        selected = {
            "risks": ["SAL-R001", "SAL-R002"],
            "controls": ["SAL-C001", "SAL-C004"],
        }
        first = self.service.attach_to_project(self.project_id, selected, actor="tester")
        second = self.service.attach_to_project(self.project_id, selected, actor="tester")
        self.assertEqual(first["created_risks"], 2)
        self.assertEqual(first["created_controls"], 2)
        self.assertEqual(second["created_risks"], 0)
        self.assertEqual(second["created_controls"], 0)
        self.assertEqual(first["risk_ids"], second["risk_ids"])
        self.assertEqual(first["control_ids"], second["control_ids"])
        with connect(self.db) as conn:
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM risks WHERE project_id=?", (self.project_id,)
            ).fetchone()[0], 2)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM internal_controls WHERE project_id=?", (self.project_id,)
            ).fetchone()[0], 2)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM control_risk_links WHERE project_id=?", (self.project_id,)
            ).fetchone()[0], 3)

    def test_existing_package_version_cannot_be_replaced_with_different_content(self):
        catalog = load_catalog()
        self.service.install_catalog(catalog)
        catalog["title_fa"] = catalog["title_fa"] + " تغییر"
        with self.assertRaisesRegex(ValueError, "نسخه"):
            self.service.install_catalog(catalog)


if __name__ == "__main__":
    unittest.main()
