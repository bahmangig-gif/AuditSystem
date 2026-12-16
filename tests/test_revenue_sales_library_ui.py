"""Headless desktop smoke test for the standalone revenue-library workspace."""
import os
import tempfile
import tkinter as tk
import unittest

from database.connection import connect
from ui.revenue_sales_library_app import RevenueSalesLibraryApp


class RevenueSalesLibraryUiSmokeTests(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = RevenueSalesLibraryApp(self.root, db_path=self.db_path)
        self.root.update_idletasks()

    def tearDown(self):
        try:
            self.root.destroy()
        finally:
            if os.path.exists(self.db_path):
                os.remove(self.db_path)

    def test_workspace_renders_catalog_and_executes_project_workflow(self):
        expected = {
            "processes": 9,
            "risks": 33,
            "controls": 32,
            "checklists": 6,
            "procedures": 20,
        }
        for collection, count in expected.items():
            self.assertEqual(
                len(self.app.library.tables[collection].get_children()), count
            )

        with connect(self.db_path) as conn:
            project_id = conn.execute(
                "INSERT INTO projects(name, period) VALUES(?, ?)",
                ("UI smoke engagement", "2026"),
            ).lastrowid

        self.app._load_projects()
        self.assertEqual(self.app.active_project_id, project_id)

        installed = self.app.library.service.install_catalog()
        self.assertTrue(installed["created"])
        attached = self.app.library.service.attach_to_project(
            project_id,
            {"risks": ["SAL-R001"], "controls": ["SAL-C001"]},
            actor="ui-smoke-test",
        )
        self.assertEqual(attached["created_risks"], 1)
        self.assertEqual(attached["created_controls"], 1)

        snapshot = self.app.library.service.create_engagement_snapshot(
            project_id,
            {"risks": ["SAL-R001"], "controls": ["SAL-C001"]},
            created_by="ui-smoke-test",
        )
        self.assertGreater(snapshot["snapshot_id"], 0)


if __name__ == "__main__":
    unittest.main()
