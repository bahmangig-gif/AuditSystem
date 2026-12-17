"""Project workpaper workspace with CSV/JSON import and export."""
from __future__ import annotations

import csv
import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from database.connection import connect
from services.workpaper_library_service import (
    WorkpaperLibraryService, parse_catalog_csv, parse_catalog_json,
)


class WorkpaperLibraryView(ttk.Frame):
    def __init__(self, parent, db_path=None, project_id_provider=None):
        super().__init__(parent)
        self.service = WorkpaperLibraryService(db_path)
        self.project_id_provider = project_id_provider or (lambda: None)
        self.templates = []
        self.instances = []
        self._build()
        self.refresh()

    def _project_id(self):
        value = self.project_id_provider()
        if value in (None, ""):
            raise ValueError("ابتدا یک پرونده حسابرسی را از بالای صفحه انتخاب کنید.")
        return int(value)

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        toolbar = ttk.Frame(self, padding=8)
        toolbar.grid(row=0, column=0, sticky="ew")
        ttk.Button(toolbar, text="ورود فهرست کاربرگ‌ها (CSV/JSON)", command=self._import).pack(side="right", padx=3)
        ttk.Button(toolbar, text="افزودن انتخاب‌ها به پرونده", command=self._attach).pack(side="right", padx=3)
        ttk.Button(toolbar, text="بازخوانی", command=self.refresh).pack(side="right", padx=3)
        ttk.Button(toolbar, text="خروجی پشتیبان JSON", command=self._export_json).pack(side="left", padx=3)
        ttk.Button(toolbar, text="خروجی CSV کاربرگ‌های پرونده", command=self._export_csv).pack(side="left", padx=3)

        body = ttk.Panedwindow(self, orient="horizontal")
        body.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        left = ttk.LabelFrame(body, text="کتابخانه کاربرگ‌ها — جست‌وجو و انتخاب", padding=8)
        right = ttk.LabelFrame(body, text="کاربرگ‌های پرونده جاری", padding=8)
        body.add(left, weight=1)
        body.add(right, weight=2)
        left.rowconfigure(1, weight=1); left.columnconfigure(0, weight=1)
        self.search_var = tk.StringVar()
        search = ttk.Entry(left, textvariable=self.search_var)
        search.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.search_var.trace_add("write", lambda *_: self._populate_templates())
        self.template_tree = ttk.Treeview(left, columns=("code","domain","type","title"),
                                          show="headings", selectmode="extended")
        for col, label, width in (("code","کد",90),("domain","چرخه",110),
                                  ("type","نوع آزمون",100),("title","عنوان کاربرگ",260)):
            self.template_tree.heading(col, text=label)
            self.template_tree.column(col, width=width, anchor="e")
        self.template_tree.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.template_tree.yview)
        self.template_tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=1, column=1, sticky="ns")

        right.rowconfigure(0, weight=1); right.columnconfigure(0, weight=1)
        self.instance_tree = ttk.Treeview(right, columns=("domain","type","title","status"),
                                          show="headings", selectmode="browse")
        for col, label, width in (("domain","چرخه",110),("type","نوع",100),
                                  ("title","عنوان",300),("status","وضعیت",120)):
            self.instance_tree.heading(col, text=label)
            self.instance_tree.column(col, width=width, anchor="e")
        self.instance_tree.grid(row=0, column=0, sticky="nsew")
        self.instance_tree.bind("<Double-1>", lambda _e: self._edit_selected())
        right_scroll = ttk.Scrollbar(right, orient="vertical", command=self.instance_tree.yview)
        self.instance_tree.configure(yscrollcommand=right_scroll.set)
        right_scroll.grid(row=0, column=1, sticky="ns")
        actions = ttk.Frame(right)
        actions.grid(row=1, column=0, sticky="ew", pady=(6,0))
        ttk.Button(actions, text="ویرایش / تکمیل کاربرگ", command=self._edit_selected).pack(side="right")
        ttk.Button(actions, text="اتصال ریسک پرونده", command=self._link_risk).pack(side="right", padx=4)
        self.status_var = tk.StringVar(value="برای مشاهده کاربرگ‌ها، پرونده جاری را انتخاب کنید.")
        ttk.Label(self, textvariable=self.status_var, anchor="e", padding=8).grid(row=2, column=0, sticky="ew")

    def refresh(self):
        try:
            self.templates = self.service.list_templates()
            self._populate_templates()
            project_id = self.project_id_provider()
            self.instances = self.service.list_project_workpapers(project_id) if project_id else []
            self.instance_tree.delete(*self.instance_tree.get_children())
            for item in self.instances:
                self.instance_tree.insert("", "end", iid=str(item["id"]),
                    values=(item["domain"], item["type"], item["title"], item["status"]))
            self.status_var.set(f"{len(self.templates)} قالب در کتابخانه؛ {len(self.instances)} کاربرگ در پرونده جاری.")
        except Exception as exc:
            self.status_var.set(f"خطا در بازخوانی: {exc}")

    def _populate_templates(self):
        if not hasattr(self, "template_tree"):
            return
        query = self.search_var.get().strip().casefold()
        self.template_tree.delete(*self.template_tree.get_children())
        for item in self.templates:
            if query and not any(query in str(item.get(key, "")).casefold()
                                 for key in ("code","domain","type","title")):
                continue
            self.template_tree.insert("", "end", iid=item["code"],
                values=(item["code"], item["domain"], item["type"], item["title"]))

    def _import(self):
        path = filedialog.askopenfilename(
            parent=self, title="انتخاب خروجی کتابخانه کاربرگ‌ها",
            filetypes=(("CSV و JSON","*.csv *.json"),("CSV","*.csv"),("JSON","*.json"),("همه فایل‌ها","*.*")))
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8-sig") as handle:
                content = handle.read()
            items = parse_catalog_csv(content) if path.lower().endswith(".csv") else parse_catalog_json(content)
            result = self.service.import_catalog(items, actor="desktop-import")
            self.refresh()
            messagebox.showinfo("ورود کتابخانه",
                f"تعداد: {result['total']}\nجدید: {result['created']}\nبه‌روزرسانی: {result['updated']}\nبدون تغییر: {result['unchanged']}", parent=self)
        except Exception as exc:
            messagebox.showerror("خطا در ورود کتابخانه", str(exc), parent=self)

    def _attach(self):
        try:
            project_id = self._project_id()
            codes = [self.template_tree.item(iid, "values")[0] for iid in self.template_tree.selection()]
            result = self.service.attach_templates(project_id, codes)
            self.refresh()
            self.status_var.set(f"{len(result['created_ids'])} کاربرگ افزوده شد؛ {len(result['existing_ids'])} مورد از قبل در پرونده بود.")
        except Exception as exc:
            messagebox.showerror("افزودن کاربرگ", str(exc), parent=self)

    def _selected_instance(self):
        selection = self.instance_tree.selection()
        if not selection:
            raise ValueError("ابتدا یک کاربرگ از پرونده را انتخاب کنید.")
        return next(item for item in self.instances if item["id"] == int(selection[0]))

    def _edit_selected(self):
        try:
            item = self._selected_instance()
            project_id = self._project_id()
        except Exception as exc:
            messagebox.showwarning("انتخاب کاربرگ", str(exc), parent=self)
            return
        dialog = tk.Toplevel(self)
        dialog.title(f"تکمیل کاربرگ — {item['title']}")
        dialog.geometry("1000x780")
        dialog.transient(self.winfo_toplevel())
        dialog.columnconfigure(0, weight=1); dialog.rowconfigure(0, weight=1)
        canvas = tk.Canvas(dialog, highlightthickness=0)
        scrollbar = ttk.Scrollbar(dialog, orient="vertical", command=canvas.yview)
        form = ttk.Frame(canvas, padding=12)
        form.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=form, anchor="nw", width=960)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0,column=0,sticky="nsew"); scrollbar.grid(row=0,column=1,sticky="ns")
        fields = {}
        definitions = (
            ("title","عنوان کاربرگ",False),
            ("procedure","روش رسیدگی / مراحل اجرا",True),
            ("assertions_json","ادعاهای مرتبط (JSON یا فهرست)",True),
            ("sampling_json","روش نمونه‌گیری (JSON)",True),
            ("evidence_notes","شواهد و مستندات",True),
            ("result","نتیجه آزمون / یافته‌ها",True),
            ("management_response","پاسخ مدیریت",True),
            ("preparer","تهیه‌کننده",False),
            ("reviewer","بررسی‌کننده",False),
            ("conclusion","نتیجه‌گیری نهایی",True),
        )
        for row, (key,label,multiline) in enumerate(definitions):
            ttk.Label(form,text=label).grid(row=row*2,column=0,sticky="e",pady=(5,1))
            if multiline:
                widget=tk.Text(form,height=4,wrap="word")
                widget.insert("1.0", item.get(key) or "")
            else:
                widget=ttk.Entry(form)
                widget.insert(0,item.get(key) or "")
            widget.grid(row=row*2+1,column=0,sticky="ew",pady=(0,4))
            fields[key]=widget
        form.columnconfigure(0,weight=1)
        def save():
            payload={}
            for key,widget in fields.items():
                payload[key]=widget.get("1.0","end-1c") if isinstance(widget,tk.Text) else widget.get()
            try:
                self.service.update_workpaper(project_id,item["id"],payload)
                dialog.destroy(); self.refresh()
            except Exception as exc:
                messagebox.showerror("ذخیره کاربرگ",str(exc),parent=dialog)
        ttk.Button(form,text="ذخیره تغییرات",command=save).grid(row=len(definitions)*2,column=0,sticky="e",pady=10)

    def _link_risk(self):
        try:
            item = self._selected_instance()
            project_id = self._project_id()
        except Exception as exc:
            messagebox.showwarning("اتصال ریسک", str(exc), parent=self)
            return
        with connect(self.service.db_path) as conn:
            risks = conn.execute("SELECT id,title FROM risks WHERE project_id=? ORDER BY title",(project_id,)).fetchall()
        if not risks:
            messagebox.showinfo("ریسک‌ها","ابتدا ریسک‌های پرونده را تعریف کنید.",parent=self); return
        choices={f"{title}  [#{rid}]":rid for rid,title in risks}
        dialog=tk.Toplevel(self); dialog.title("اتصال کاربرگ به ریسک"); dialog.transient(self.winfo_toplevel())
        value=tk.StringVar()
        ttk.Label(dialog,text="ریسک پرونده:").pack(anchor="e",padx=12,pady=8)
        combo=ttk.Combobox(dialog,textvariable=value,values=list(choices),state="readonly",width=65)
        combo.pack(padx=12,pady=4)
        if item.get("risk_id"):
            for label,rid in choices.items():
                if rid==item["risk_id"]: value.set(label); break
        def save():
            risk_id=choices.get(value.get())
            if not risk_id: return
            try:
                with connect(self.service.db_path) as conn:
                    conn.execute(
                        "UPDATE workpapers SET risk_id=? WHERE id=? AND project_id=? AND status IN ('پیش‌نویس','نیازمند اصلاح')",
                        (risk_id,item["id"],project_id))
                dialog.destroy(); self.refresh()
            except Exception as exc:
                messagebox.showerror("اتصال ریسک",str(exc),parent=dialog)
        ttk.Button(dialog,text="ذخیره ارتباط",command=save).pack(pady=10)

    def _export_json(self):
        try:
            payload = self.service.export_project(self._project_id())
            path = filedialog.asksaveasfilename(parent=self,defaultextension=".json",
                filetypes=(("JSON","*.json"),),initialfile="auditpro_workpapers_backup.json")
            if not path: return
            with open(path,"w",encoding="utf-8") as handle:
                json.dump(payload,handle,ensure_ascii=False,indent=2)
            self.status_var.set("نسخه پشتیبان JSON ذخیره شد.")
        except Exception as exc:
            messagebox.showerror("خروجی JSON",str(exc),parent=self)

    def _export_csv(self):
        try:
            items=self.service.list_project_workpapers(self._project_id())
            path=filedialog.asksaveasfilename(parent=self,defaultextension=".csv",
                filetypes=(("CSV","*.csv"),),initialfile="auditpro_workpapers.csv")
            if not path: return
            columns=("template_code","domain","type","title","procedure","assertions_json",
                     "sampling_json","evidence_notes","result","management_response","preparer",
                     "reviewer","conclusion","status")
            with open(path,"w",encoding="utf-8-sig",newline="") as handle:
                writer=csv.DictWriter(handle,fieldnames=columns,extrasaction="ignore")
                writer.writeheader(); writer.writerows(items)
            self.status_var.set("خروجی CSV کاربرگ‌های پرونده ذخیره شد.")
        except Exception as exc:
            messagebox.showerror("خروجی CSV",str(exc),parent=self)
