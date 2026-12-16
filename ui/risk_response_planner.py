"""Stage-7 dialog for converting assessed risks into linked audit responses."""
import tkinter as tk
from tkinter import ttk, messagebox

from services.risk_based_program_service import RiskBasedProgramService


class RiskResponsePlannerDialog:
    def __init__(self, parent, db_path, project_id, on_changed=None):
        self.parent = parent
        self.project_id = project_id
        self.service = RiskBasedProgramService(db_path)
        self.on_changed = on_changed
        self.window = tk.Toplevel(parent)
        self.window.title("طراحی پاسخ حسابرسی بر مبنای ریسک – مرحله ۷")
        self.window.geometry("1120x700")
        self.window.transient(parent)
        self._build()
        self.refresh()

    def _build(self):
        shell = ttk.Frame(self.window, padding=12)
        shell.pack(fill="both", expand=True)
        ttk.Label(shell, text=(
            "ریسک ارزیابی‌شده را انتخاب کنید. برنامه و آزمون‌ها به همان ریسک، حساب‌ها و ادعاهای پرونده جاری متصل می‌شوند؛ "
            "هیچ برنامه یا آزمون تکراری ایجاد نمی‌شود."
        ), wraplength=1050, justify="right").pack(fill="x", pady=(0, 10))
        self.tree = ttk.Treeview(shell, columns=("score", "accounts", "assertions", "programs", "tests", "issues"), show="tree headings", height=12)
        self.tree.heading("#0", text="ریسک")
        for col, title in (("score", "ریسک باقیمانده"), ("accounts", "حساب‌ها"), ("assertions", "ادعاها"),
                           ("programs", "برنامه‌ها"), ("tests", "آزمون‌ها"), ("issues", "موارد ناقص")):
            self.tree.heading(col, text=title)
        self.tree.column("#0", width=230, anchor="e")
        self.tree.column("score", width=95, anchor="center")
        self.tree.column("accounts", width=190, anchor="e")
        self.tree.column("assertions", width=150, anchor="e")
        self.tree.column("programs", width=75, anchor="center")
        self.tree.column("tests", width=75, anchor="center")
        self.tree.column("issues", width=250, anchor="e")
        self.tree.pack(fill="both", expand=True)

        options = ttk.LabelFrame(shell, text="نوع پاسخ حسابرسی برای ریسک انتخاب‌شده", padding=10)
        options.pack(fill="x", pady=10)
        self.control_var = tk.BooleanVar(value=False)
        self.substantive_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options, text="ایجاد آزمون کنترل (نیازمند اتصال کنترل در مرحله ۵)", variable=self.control_var).pack(anchor="e")
        ttk.Checkbutton(options, text="ایجاد آزمون محتوا", variable=self.substantive_var).pack(anchor="e")
        ttk.Label(options, text="توجیه یا توضیح طراحی (اختیاری)").pack(anchor="e", pady=(6, 2))
        self.rationale_var = tk.StringVar(value="")
        ttk.Entry(options, textvariable=self.rationale_var).pack(fill="x")

        actions = ttk.Frame(shell)
        actions.pack(fill="x", pady=(4, 0))
        ttk.Button(actions, text="ایجاد / تکمیل برنامه و آزمون‌ها", command=self.generate).pack(side="right", padx=4)
        ttk.Button(actions, text="نمایش موارد نیازمند بازبینی", command=self.show_reviews).pack(side="right", padx=4)
        ttk.Button(actions, text="تازه‌سازی", command=self.refresh).pack(side="left")
        self.status = ttk.Label(shell, text="", anchor="e")
        self.status.pack(fill="x", pady=(8, 0))

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        try:
            for item in self.service.list_risk_coverage(self.project_id):
                risk_id = str(item["risk_id"])
                accounts = "، ".join(x["account_name"] for x in item["accounts"]) or "—"
                assertions = "، ".join(item["assertions"]) or "—"
                score = item["residual_score"] if item["residual_score"] is not None else "—"
                issues = "؛ ".join(item["issues"]) or "—"
                self.tree.insert("", "end", iid=risk_id, text=item["title"], values=(score, accounts, assertions,
                    item["program_count"], item["test_count"], issues))
            self.status.configure(text="فهرست ریسک‌ها و میزان پوشش به‌روزرسانی شد.")
        except Exception as exc:
            messagebox.showerror("بارگذاری ریسک‌ها", str(exc), parent=self.window)

    def generate(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("انتخاب ریسک", "ابتدا یک ریسک را انتخاب کنید.", parent=self.window)
            return
        try:
            result = self.service.generate_response(self.project_id, int(selected[0]),
                include_control_test=self.control_var.get(),
                include_substantive_test=self.substantive_var.get(),
                rationale=self.rationale_var.get())
            created = sum(1 for x in result["tests"] if x["created"])
            self.status.configure(text=f"برنامه #{result['program_id']}؛ تعداد آزمون جدید: {created}. ارتباط‌ها ثبت و تکرارها کنترل شدند.")
            self.refresh()
            if self.on_changed:
                self.on_changed()
            messagebox.showinfo("پاسخ حسابرسی ثبت شد", self.status.cget("text"), parent=self.window)
        except Exception as exc:
            messagebox.showerror("طراحی پاسخ حسابرسی", str(exc), parent=self.window)

    def show_reviews(self):
        try:
            rows = self.service.programs_needing_review(self.project_id)
        except Exception as exc:
            messagebox.showerror("بازبینی برنامه‌ها", str(exc), parent=self.window)
            return
        win = tk.Toplevel(self.window)
        win.title("برنامه‌های نیازمند بازبینی")
        win.geometry("850x460")
        tree = ttk.Treeview(win, columns=("program", "reason"), show="headings")
        tree.heading("program", text="برنامه حسابرسی")
        tree.heading("reason", text="علت بازبینی")
        tree.column("program", width=260, anchor="e")
        tree.column("reason", width=560, anchor="e")
        tree.pack(fill="both", expand=True, padx=10, pady=10)
        for row in rows:
            tree.insert("", "end", iid=f"{row['program_id']}:{row['risk_id']}", values=(row["program_title"], row["reason"]))
        def acknowledge():
            chosen = tree.selection()
            if not chosen:
                messagebox.showwarning("انتخاب برنامه", "یک برنامه را انتخاب کنید.", parent=win)
                return
            program_id, risk_id = map(int, chosen[0].split(":"))
            try:
                self.service.acknowledge_review(self.project_id, program_id, risk_id)
                tree.delete(chosen[0])
                messagebox.showinfo("بازبینی ثبت شد", "مبنای ارزیابی فعلی به‌عنوان مبنای بازبینی ثبت شد. این عملیات به‌معنای تصویب برنامه نیست.", parent=win)
            except Exception as exc:
                messagebox.showerror("ثبت بازبینی", str(exc), parent=win)
        ttk.Button(win, text="ثبت انجام بازبینی", command=acknowledge).pack(anchor="e", padx=10, pady=(0, 10))
        if not rows:
            messagebox.showinfo("وضعیت بازبینی", "در حال حاضر برنامه‌ای با تغییر ارزیابی شناسایی نشد.", parent=win)
