"""Reusable Tkinter workspace for the Revenue, Sales and Receivables audit library.

This view is intentionally independent from the legacy view-mixin package so it can
be integrated into the desktop workspace without creating a parallel data store.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox

from services.revenue_sales_library_service import RevenueSalesLibraryService


class RevenueSalesLibraryView(ttk.Frame):
    def __init__(self, parent, db_path=None, project_id_provider=None, on_status=None):
        super().__init__(parent)
        self.service = RevenueSalesLibraryService(db_path)
        self.project_id_provider = project_id_provider or (lambda: None)
        self.on_status = on_status or self._default_status
        self.catalog = self.service.load()
        self.tables = {}
        self._build()

    def _default_status(self, message):
        messagebox.showinfo("کتابخانه حسابرسی فروش و درآمد", message, parent=self)

    def _status(self, message):
        self.on_status(message)

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self, padding=(12, 10))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(
            header, text=self.catalog.get("title_fa", "کتابخانه حسابرسی فروش و درآمد"),
            font=("TkDefaultFont", 14, "bold")
        ).grid(row=0, column=0, sticky="e")
        ttk.Label(
            header, text=f'{self.catalog.get("title_en", "")}  |  '
                         f'نسخه {self.catalog.get("version", "—")}  |  '
                         f'{self.catalog.get("publication_status", "—")}'
        ).grid(row=1, column=0, sticky="e", pady=(4, 0))

        actions = ttk.Frame(self, padding=(12, 0, 12, 8))
        actions.grid(row=1, column=0, sticky="ew")
        ttk.Button(actions, text="نصب / به‌روزرسانی نسخه کتابخانه",
                   command=self._install).pack(side="right", padx=3)
        ttk.Button(actions, text="افزودن ریسک‌ها و کنترل‌های انتخابی به پرونده",
                   command=self._attach).pack(side="right", padx=3)
        ttk.Button(actions, text="ثبت snapshot انتخاب‌ها در پرونده",
                   command=self._snapshot).pack(side="right", padx=3)
        ttk.Button(actions, text="بازخوانی کتابخانه",
                   command=self._reload).pack(side="left", padx=3)

        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self._add_table("processes", "فرایندها", ("شناسه", "عنوان فارسی", "عنوان انگلیسی"),
                        lambda x: (x.get("id"), x.get("title_fa"), x.get("title_en", "")))
        self._add_table("risks", "ریسک‌ها", ("شناسه", "عنوان", "وضعیت", "ادعاها / مراجع"),
                        lambda x: (x.get("id"), x.get("title_fa"), x.get("status", ""),
                                   "، ".join(x.get("assertions", []) + x.get("standard_refs", []))))
        self._add_table("controls", "کنترل‌ها", ("شناسه", "عنوان", "مالک", "تناوب"),
                        lambda x: (x.get("id"), x.get("title_fa"), x.get("owner_role", ""),
                                   x.get("frequency", "")))
        self._add_table("checklists", "چک‌لیست‌ها", ("شناسه", "عنوان", "تعداد سؤال", "وضعیت محتوا"),
                        lambda x: (x.get("id"), x.get("title_fa"), x.get("question_count", 0),
                                   x.get("content_status", ""))
                        )
        self._add_table("procedures", "روش‌های رسیدگی", ("شناسه", "عنوان", "نوع"),
                        lambda x: (x.get("id"), x.get("title_fa"), x.get("procedure_type", "")))

        footer = ttk.Label(
            self,
            text="توجه: متن چک‌لیست‌های این نسخه بازسازی‌شده و پیش از انتشار نیازمند تطبیق با متن مصوب است.",
            foreground="#8A5A00", padding=(12, 0, 12, 8)
        )
        footer.grid(row=3, column=0, sticky="e")

    def _add_table(self, collection, title, columns, row_mapper):
        page = ttk.Frame(self.notebook, padding=8)
        page.rowconfigure(0, weight=1)
        page.columnconfigure(0, weight=1)
        keys = tuple(f"c{i}" for i in range(len(columns)))
        tree = ttk.Treeview(page, columns=keys, show="headings", selectmode="extended")
        for key, heading in zip(keys, columns):
            tree.heading(key, text=heading)
            tree.column(key, width=170 if key == keys[0] else 260, anchor="e", stretch=True)
        scroll = ttk.Scrollbar(page, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.notebook.add(page, text=title)
        self.tables[collection] = tree
        self._populate_table(collection, row_mapper)

    def _populate_table(self, collection, row_mapper):
        tree = self.tables[collection]
        tree.delete(*tree.get_children())
        for item in self.catalog.get(collection, []):
            values = tuple("" if value is None else str(value) for value in row_mapper(item))
            tree.insert("", "end", iid=item["id"], values=values)

    def _selected_ids(self):
        return {name: list(tree.selection()) for name, tree in self.tables.items()}

    def _current_project_id(self):
        project_id = self.project_id_provider()
        if project_id in (None, ""):
            raise ValueError("ابتدا یک پرونده حسابرسی را انتخاب کنید.")
        return int(project_id)

    def _install(self):
        try:
            result = self.service.install_catalog()
            self._status("نسخه کتابخانه با موفقیت نصب شد. شناسه نسخه: "
                         f'{result["package_version_id"]}')
        except Exception as exc:
            messagebox.showerror("خطا در نصب کتابخانه", str(exc), parent=self)

    def _attach(self):
        try:
            project_id = self._current_project_id()
            selected = self._selected_ids()
            if not selected.get("risks") and not selected.get("controls"):
                raise ValueError("حداقل یک ریسک یا کنترل را انتخاب کنید.")
            result = self.service.attach_to_project(
                project_id,
                {"risks": selected.get("risks", []),
                 "controls": selected.get("controls", [])},
            )
            self._status(
                f'اتصال به پرونده {project_id} انجام شد؛ '
                f'{result["created_risks"]} ریسک و '
                f'{result["created_controls"]} کنترل جدید ثبت شد.'
            )
        except Exception as exc:
            messagebox.showerror("خطا در اتصال به پرونده", str(exc), parent=self)

    def _snapshot(self):
        try:
            project_id = self._current_project_id()
            selected = self._selected_ids()
            if not any(selected.values()):
                raise ValueError("برای snapshot حداقل یک قلم از کتابخانه را انتخاب کنید.")
            result = self.service.create_engagement_snapshot(project_id, selected)
            self._status(
                f'نسخه ثابت محتوای انتخابی ثبت شد. شناسه snapshot: {result["snapshot_id"]}'
            )
        except Exception as exc:
            messagebox.showerror("خطا در ثبت snapshot", str(exc), parent=self)

    def _reload(self):
        self.catalog = self.service.load()
        for collection in self.tables:
            mapper = {
                "processes": lambda x: (x.get("id"), x.get("title_fa"), x.get("title_en", "")),
                "risks": lambda x: (x.get("id"), x.get("title_fa"), x.get("status", ""),
                                    "، ".join(x.get("assertions", []) + x.get("standard_refs", []))),
                "controls": lambda x: (x.get("id"), x.get("title_fa"), x.get("owner_role", ""),
                                       x.get("frequency", "")),
                "checklists": lambda x: (x.get("id"), x.get("title_fa"), x.get("question_count", 0),
                                         x.get("content_status", "")),
                "procedures": lambda x: (x.get("id"), x.get("title_fa"), x.get("procedure_type", "")),
            }[collection]
            self._populate_table(collection, mapper)
        self._status("محتوای کتابخانه بازخوانی شد.")
