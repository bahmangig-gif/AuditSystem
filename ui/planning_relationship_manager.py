"""Tkinter UI for explicit, project-scoped planning relationships."""
import tkinter as tk
from tkinter import ttk, messagebox

from database.connection import connect
from services.planning_integration_service import PlanningIntegrationService


KINDS = {
    "control_risk": ("کنترل ↔ ریسک", "internal_controls", "control_id", "risks", "risk_id", "کنترل", "ریسک"),
    "program_risk": ("برنامه حسابرسی ↔ ریسک", "audit_programs", "program_id", "risks", "risk_id", "برنامه", "ریسک"),
    "test_risk": ("آزمون ↔ ریسک", "audit_tests", "test_id", "risks", "risk_id", "آزمون", "ریسک"),
    "test_control": ("آزمون ↔ کنترل", "audit_tests", "test_id", "internal_controls", "control_id", "آزمون", "کنترل"),
}


class PlanningRelationshipManager:
    def __init__(self, parent, db_path, project_id):
        if not project_id:
            messagebox.showwarning("پرونده انتخاب نشده", "ابتدا یک پرونده جاری انتخاب کنید.", parent=parent)
            return
        self.db_path = str(db_path)
        self.project_id = project_id
        self.service = PlanningIntegrationService(self.db_path)
        self.window = tk.Toplevel(parent)
        self.window.title("مدیریت ارتباط ریسک‌ها، کنترل‌ها و آزمون‌ها")
        self.window.geometry("1050x650")
        self.window.transient(parent)
        self._build()

    def _records(self, table):
        extra = " AND archived_at IS NULL" if table == "internal_controls" else ""
        with connect(self.db_path) as conn:
            rows = conn.execute(
                f"SELECT id, title FROM {table} WHERE project_id=?{extra} ORDER BY title, id",
                (self.project_id,),
            ).fetchall()
        return [(int(row[0]), str(row[1])) for row in rows]

    def _build(self):
        shell = ttk.Frame(self.window, padding=12)
        shell.pack(fill="both", expand=True)
        ttk.Label(shell, text="ارتباط‌ها فقط در محدوده پرونده جاری ثبت می‌شوند؛ تعریف اصلی ریسک و کنترل حذف یا کپی نمی‌شود.",
                  wraplength=950, justify="right").pack(fill="x", pady=(0, 10))
        self.notebook = ttk.Notebook(shell)
        self.notebook.pack(fill="both", expand=True)
        self.tabs = {}
        for kind, config in KINDS.items():
            title, left_table, _lc, right_table, _rc, left_label, right_label = config
            frame = ttk.Frame(self.notebook, padding=10)
            self.notebook.add(frame, text=title)
            self.tabs[kind] = {"frame": frame, "config": config}
            self._build_tab(kind, frame, left_table, right_table, left_label, right_label)
        footer = ttk.Frame(shell)
        footer.pack(fill="x", pady=(8, 0))
        self.summary = ttk.Label(footer, text="")
        self.summary.pack(side="right")
        ttk.Button(footer, text="به‌روزرسانی شاخص پوشش", command=self._refresh_summary).pack(side="left")
        self._refresh_summary()

    def _build_tab(self, kind, frame, left_table, right_table, left_label, right_label):
        controls = ttk.Frame(frame)
        controls.pack(fill="x", pady=(0, 10))
        left_records, right_records = self._records(left_table), self._records(right_table)
        left_map = {f"{title}  [#{rid}]": rid for rid, title in left_records}
        right_map = {f"{title}  [#{rid}]": rid for rid, title in right_records}
        ttk.Label(controls, text=left_label).grid(row=0, column=0, sticky="e", padx=5)
        left_var, right_var = tk.StringVar(), tk.StringVar()
        left_combo = ttk.Combobox(controls, textvariable=left_var, values=list(left_map), state="readonly", width=38)
        left_combo.grid(row=1, column=0, sticky="ew", padx=5)
        ttk.Label(controls, text=right_label).grid(row=0, column=1, sticky="e", padx=5)
        right_combo = ttk.Combobox(controls, textvariable=right_var, values=list(right_map), state="readonly", width=38)
        right_combo.grid(row=1, column=1, sticky="ew", padx=5)
        rationale = tk.StringVar()
        ttk.Label(controls, text="توجیه ارتباط (اختیاری)").grid(row=0, column=2, sticky="e", padx=5)
        ttk.Entry(controls, textvariable=rationale, width=34).grid(row=1, column=2, sticky="ew", padx=5)
        controls.columnconfigure(0, weight=1); controls.columnconfigure(1, weight=1); controls.columnconfigure(2, weight=1)
        tree = ttk.Treeview(frame, columns=("left", "right", "rationale"), show="headings", height=14)
        tree.heading("left", text=left_label); tree.heading("right", text=right_label); tree.heading("rationale", text="توجیه")
        tree.column("left", width=300, anchor="e"); tree.column("right", width=300, anchor="e"); tree.column("rationale", width=300, anchor="e")
        tree.pack(fill="both", expand=True)
        actions = ttk.Frame(frame); actions.pack(fill="x", pady=(8, 0))
        def refresh():
            tree.delete(*tree.get_children())
            for row in self.service.list_links(self.project_id, kind):
                tree.insert("", "end", iid=str(row["id"]), values=(row["left_title"], row["right_title"], row.get("rationale", "")))
        def add():
            left_key, right_key = left_var.get(), right_var.get()
            if left_key not in left_map or right_key not in right_map:
                messagebox.showwarning("انتخاب ناقص", "هر دو رکورد را انتخاب کنید.", parent=self.window); return
            try:
                left_id, right_id = left_map[left_key], right_map[right_key]
                method_name = {"control_risk": "link_control_to_risk", "program_risk": "link_program_to_risk",
                               "test_risk": "link_test_to_risk", "test_control": "link_test_to_control"}[kind]
                getattr(self.service, method_name)(self.project_id, left_id, right_id, rationale.get())
                rationale.set(""); refresh(); self._refresh_summary()
            except Exception as exc:
                messagebox.showerror("ثبت ارتباط ناموفق", str(exc), parent=self.window)
        def remove():
            selected = tree.selection()
            if not selected:
                messagebox.showinfo("انتخاب ارتباط", "ابتدا یک ارتباط را انتخاب کنید.", parent=self.window); return
            if not messagebox.askyesno("حذف ارتباط", "فقط ارتباط انتخاب‌شده حذف شود؟ رکوردهای اصلی باقی می‌مانند.", parent=self.window): return
            try:
                self.service.unlink(kind, self.project_id, int(selected[0])); refresh(); self._refresh_summary()
            except Exception as exc:
                messagebox.showerror("حذف ارتباط ناموفق", str(exc), parent=self.window)
        ttk.Button(actions, text="ثبت ارتباط", command=add).pack(side="right")
        ttk.Button(actions, text="حذف ارتباط انتخاب‌شده", command=remove).pack(side="right", padx=8)
        ttk.Button(actions, text="تازه‌سازی", command=refresh).pack(side="left")
        refresh()

    def _refresh_summary(self):
        try:
            data = self.service.planning_snapshot(self.project_id)
            self.summary.configure(text=(
                f"ریسک بدون برنامه: {data['risks_without_program']}  |  "
                f"ریسک ارزیابی‌نشده: {data['unassessed_risks']}  |  "
                f"کنترل متصل به ریسک: {data['controls_linked_to_risks']}  |  "
                f"آزمون متصل به کنترل: {data['tests_linked_to_controls']}"
            ))
        except Exception as exc:
            self.summary.configure(text=f"خطا در محاسبه شاخص‌ها: {exc}")
