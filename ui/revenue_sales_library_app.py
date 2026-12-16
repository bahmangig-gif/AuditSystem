"""Standalone desktop entry point for the versioned revenue audit library.

This launch mode deliberately avoids importing legacy.audit_app because the
repository currently lacks its historical ui.views mixins. It uses the same
SQLite database, application service and library view as the integrated app.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox

from config.settings import DATABASE_PATH
from database.connection import connect
from database.migrations import ensure_schema
from ui.revenue_sales_library_view import RevenueSalesLibraryView


class RevenueSalesLibraryApp:
    def __init__(self, root: tk.Tk, db_path=None):
        self.root = root
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

        root.title("AuditPro — کتابخانه حسابرسی فروش و درآمد")
        root.geometry("1440x900")
        root.minsize(1050, 680)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        selector = ttk.LabelFrame(root, text="پرونده حسابرسی فعال", padding=10)
        selector.grid(row=0, column=0, sticky="ew", padx=12, pady=10)
        selector.columnconfigure(1, weight=1)

        ttk.Label(selector, text="انتخاب پرونده:").grid(row=0, column=0, padx=5)
        self.project_var = tk.StringVar()
        self.project_combo = ttk.Combobox(
            selector, textvariable=self.project_var, state="readonly", width=65
        )
        self.project_combo.grid(row=0, column=1, sticky="ew", padx=5)
        self.project_combo.bind("<<ComboboxSelected>>", self._on_project_selected)
        ttk.Button(selector, text="ایجاد پرونده جدید", command=self._create_project).grid(
            row=0, column=2, padx=5
        )
        ttk.Button(selector, text="بازخوانی پرونده‌ها", command=self._load_projects).grid(
            row=0, column=3, padx=5
        )

        self.project_ids = {}
        self.active_project_id = None
        self.library = RevenueSalesLibraryView(
            root,
            db_path=self.db_path,
            project_id_provider=lambda: self.active_project_id,
        )
        self.library.grid(row=1, column=0, sticky="nsew")
        self._load_projects()

    def _load_projects(self):
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id, name, period FROM projects ORDER BY id DESC"
            ).fetchall()
        self.project_ids = {
            f"{name} | دوره {period} | شناسه {project_id}": project_id
            for project_id, name, period in rows
        }
        values = list(self.project_ids)
        self.project_combo["values"] = values
        if values:
            current = next(
                (label for label, pid in self.project_ids.items()
                 if pid == self.active_project_id),
                values[0],
            )
            self.project_var.set(current)
            self.active_project_id = self.project_ids[current]
        else:
            self.project_var.set("")
            self.active_project_id = None

    def _on_project_selected(self, _event=None):
        self.active_project_id = self.project_ids.get(self.project_var.get())

    def _create_project(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("ایجاد پرونده حسابرسی")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        body = ttk.Frame(dialog, padding=16)
        body.grid(sticky="nsew")
        ttk.Label(body, text="نام پرونده:").grid(row=0, column=0, sticky="e", pady=5)
        name_var = tk.StringVar()
        name_entry = ttk.Entry(body, textvariable=name_var, width=42)
        name_entry.grid(row=0, column=1, pady=5)
        ttk.Label(body, text="دوره مالی:").grid(row=1, column=0, sticky="e", pady=5)
        period_var = tk.StringVar(value="1405")
        ttk.Entry(body, textvariable=period_var, width=42).grid(row=1, column=1, pady=5)

        def save():
            name, period = name_var.get().strip(), period_var.get().strip()
            if not name or not period:
                messagebox.showwarning(
                    "اطلاعات ناقص", "نام پرونده و دوره مالی را وارد کنید.", parent=dialog
                )
                return
            try:
                with connect(self.db_path) as conn:
                    cur = conn.execute(
                        "INSERT INTO projects(name, period) VALUES(?, ?)", (name, period)
                    )
                    new_id = cur.lastrowid
                dialog.destroy()
                self._load_projects()
                for label, project_id in self.project_ids.items():
                    if project_id == new_id:
                        self.project_var.set(label)
                        self.active_project_id = new_id
                        break
            except Exception as exc:
                messagebox.showerror("خطا در ایجاد پرونده", str(exc), parent=dialog)

        actions = ttk.Frame(body)
        actions.grid(row=2, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(actions, text="ذخیره پرونده", command=save).pack(side="right", padx=4)
        ttk.Button(actions, text="انصراف", command=dialog.destroy).pack(side="right", padx=4)
        name_entry.focus_set()


def launch():
    root = tk.Tk()
    RevenueSalesLibraryApp(root)
    root.mainloop()
