import os
import tempfile
import tkinter as tk
import unittest

from database.connection import connect
from database.migrations import ensure_schema
from ui.revenue_sales_library_app import RevenueSalesLibraryApp


class WorkpaperLibraryUiSmokeTests(unittest.TestCase):
    def test_standalone_window_contains_workpaper_tab(self):
        fd, db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ensure_schema(db_path)
        root = tk.Tk()
        root.withdraw()
        try:
            with connect(db_path) as conn:
                conn.execute(
                    "INSERT INTO projects(name,period) VALUES(?,?)",
                    ("پرونده رابط کاربری", "1405"),
                )
            app = RevenueSalesLibraryApp(root, db_path=db_path)
            self.assertEqual(app.tabs.index("end"), 2)
            self.assertIsNotNone(app.workpapers)
            self.assertEqual(len(app.workpapers.instances), 0)
        finally:
            root.destroy()
            if os.path.exists(db_path):
                os.remove(db_path)


if __name__ == "__main__":
    unittest.main()
