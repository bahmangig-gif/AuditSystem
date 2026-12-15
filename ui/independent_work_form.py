"""Reusable maximized work-form window for audit planning stages.

The component deliberately delegates persistence and audit-trail ownership to
existing domain services. It is a presentation layer and does not create a
parallel data store.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox

from core.pastel_theme import get_font, style_text_widget, style_window


class IndependentWorkForm:
    """A large, sectioned work environment backed by caller-owned services.

    `sections` is an iterable of (section_key, title, fields), where each field
    is (field_key, label, multiline). `on_save(section_key, payload)` persists
    one section; `on_save_stage(status, notes)` persists stage metadata.
    """

    def __init__(self, parent, *, title, subtitle, project_label, sections,
                 initial_payloads=None, status="شروع‌نشده", notes="",
                 statuses=(), on_save=None, on_save_stage=None,
                 on_history=None):
        self.parent = parent
        self.sections = tuple(sections or ())
        self.initial_payloads = initial_payloads or {}
        self.on_save = on_save
        self.on_save_stage = on_save_stage
        self.on_history = on_history
        self.vars = {}
        self.widgets = {}
        self._saved_payloads = {}
        self._saved_status = status
        self._saved_notes = notes or ""

        self.window = tk.Toplevel(parent)
        self.window.title(title)
        self.window.transient(parent.winfo_toplevel())
        style_window(self.window, min_width=900, min_height=620)
        self._maximize()
        self._build(title, subtitle, project_label, status, notes, tuple(statuses))
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self._bind_keyboard_shortcuts()
        # Keep the work form non-modal so it remains independently
        # usable without locking the main AuditPro window.
        self.window.resizable(True, True)
        self.window.lift()
        self.window.focus_set()

    def _bind_keyboard_shortcuts(self):
        """Bind only actions supported by this section-based work form."""
        tag = f"AuditProIndependentWork_{id(self)}"
        self.window.bind_class(tag, "<Control-s>", lambda _e: self._save_active_section() or "break")
        self.window.bind_class(tag, "<Escape>", self._escape_close)
        self.window.bind_class(tag, "<Control-Home>", lambda _e: self._select_section(0))
        self.window.bind_class(tag, "<Control-End>", lambda _e: self._select_section(-1))
        self.window.bind_class(tag, "<Alt-Left>", lambda _e: self._move_section(-1))
        self.window.bind_class(tag, "<Alt-Right>", lambda _e: self._move_section(1))

        editable = {"Entry", "TEntry", "Text", "TCombobox", "Combobox", "Spinbox", "TSpinbox"}

        def attach(widget):
            try:
                tags = tuple(widget.bindtags())
                if tag not in tags:
                    widget.bindtags((tag, *tags))
                for child in widget.winfo_children():
                    attach(child)
            except (tk.TclError, AttributeError):
                return

        # Keep native cursor and dropdown behavior for editable controls.
        for sequence in ("<Control-Home>", "<Control-End>", "<Alt-Left>", "<Alt-Right>"):
            self.window.bind_class(
                tag, sequence,
                self._editable_shortcut_guard(sequence, editable),
            )
        attach(self.window)

    def _editable_shortcut_guard(self, sequence, editable_classes):
        action = {
            "<Control-Home>": lambda: self._select_section(0),
            "<Control-End>": lambda: self._select_section(-1),
            "<Alt-Left>": lambda: self._move_section(-1),
            "<Alt-Right>": lambda: self._move_section(1),
        }[sequence]

        def handle(event):
            try:
                if event.widget.winfo_class() in editable_classes:
                    return None
            except (tk.TclError, AttributeError):
                pass
            action()
            return "break"
        return handle

    def _escape_close(self, event):
        try:
            if event.widget.winfo_class() in {"Entry", "TEntry", "Text", "TCombobox", "Combobox", "Spinbox", "TSpinbox"}:
                return None
        except (tk.TclError, AttributeError):
            pass
        self.close()
        return "break"

    def _select_section(self, index):
        count = self.notebook.index("end")
        if count:
            self.notebook.select(0 if index == 0 else count - 1)
        return "break"

    def _move_section(self, delta):
        count = self.notebook.index("end")
        if not count:
            return "break"
        current = self.notebook.index(self.notebook.select())
        self.notebook.select(max(0, min(count - 1, current + delta)))
        return "break"

    def _maximize(self):
        try:
            self.window.state("zoomed")
        except tk.TclError:
            try:
                width = self.window.winfo_screenwidth()
                height = self.window.winfo_screenheight()
                self.window.geometry(f"{width}x{height}+0+0")
            except tk.TclError:
                self.window.geometry("1100x760")

    def _build(self, title, subtitle, project_label, status, notes, statuses):
        shell = ttk.Frame(self.window, padding=14)
        shell.pack(fill="both", expand=True)
        header = ttk.Frame(shell)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text=title, font=get_font("title")).pack(anchor="e")
        ttk.Label(header, text=subtitle, foreground="#667085", wraplength=1200,
                  justify="right").pack(anchor="e", fill="x", pady=(3, 5))
        ttk.Label(header, text=project_label, font=get_font("section")).pack(anchor="e")

        meta = ttk.Frame(shell, padding=(10, 8))
        meta.pack(fill="x", pady=(0, 8))
        ttk.Label(meta, text="وضعیت مرحله:").pack(side="right", padx=(8, 4))
        self.status_var = tk.StringVar(value=status)
        self.status_combo = ttk.Combobox(meta, textvariable=self.status_var,
                                         values=statuses, state="readonly", width=20)
        self.status_combo.pack(side="right")
        ttk.Label(meta, text="اطلاعات هر بخش جداگانه ذخیره می‌شود.",
                  foreground="#667085").pack(side="left")

        self.notebook = ttk.Notebook(shell)
        self.notebook.pack(fill="both", expand=True)
        if not self.sections:
            empty = ttk.Frame(self.notebook, padding=20)
            self.notebook.add(empty, text="اطلاعات مرحله")
            ttk.Label(empty, text="برای این مرحله هنوز فرم تخصصی به این زیرساخت منتقل نشده است.",
                      wraplength=900, justify="right").pack(anchor="e")
        for section_key, section_title, fields in self.sections:
            self._add_section(section_key, section_title, fields)

        notes_frame = ttk.LabelFrame(shell, text="یادداشت تکمیلی مرحله", padding=8)
        notes_frame.pack(fill="x", pady=(8, 0))
        self.notes_widget = style_text_widget(tk.Text(notes_frame, height=3, wrap="word"),
                                              height=3, wrap="word", role="body")
        self.notes_widget.pack(fill="x", expand=True)
        self.notes_widget.insert("1.0", notes or "")

        toolbar = ttk.Frame(shell)
        toolbar.pack(fill="x", pady=(0, 6))
        ttk.Button(toolbar, text="ذخیره بخش فعال", command=self._save_active_section).pack(side="right", padx=3)
        ttk.Button(toolbar, text="ذخیره وضعیت", command=self._save_stage).pack(side="right", padx=3)
        ttk.Button(toolbar, text="بازنشانی بخش فعال", command=self._reset_active_section).pack(side="right", padx=3)

        footer = ttk.Frame(shell)
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(footer, text="ذخیره وضعیت و یادداشت", command=self._save_stage).pack(side="right")
        if self.on_history:
            ttk.Button(footer, text="تاریخچه مرحله", command=self.on_history).pack(side="right", padx=8)
        ttk.Button(footer, text="بستن فرم", command=self.close).pack(side="left")
        self.feedback = ttk.Label(footer, text="", foreground="#28745C")
        self.feedback.pack(side="left", padx=12)

    def _add_section(self, section_key, section_title, fields):
        outer = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(outer, text=section_title)
        canvas = tk.Canvas(outer, highlightthickness=0, takefocus=1)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        form = ttk.Frame(canvas, padding=8)
        form.bind(
            "<Configure>",
            lambda _e, c=canvas: c.after_idle(
                lambda: c.configure(scrollregion=c.bbox("all"))
            ),
        )
        canvas_id = canvas.create_window((0, 0), window=form, anchor="nw")
        canvas.bind("<Configure>", lambda e, c=canvas, item=canvas_id: c.itemconfigure(item, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.vars[section_key] = {}
        self.widgets[section_key] = {}
        saved = self.initial_payloads.get(section_key, {})
        for row, (field_key, label, multiline) in enumerate(fields):
            ttk.Label(form, text=label, font=get_font("body")).grid(
                row=row * 2, column=0, sticky="e", padx=8, pady=(9, 3))
            value = str(saved.get(field_key, "") or "")
            if multiline:
                widget = style_text_widget(tk.Text(form, height=5, wrap="word"),
                                           height=5, wrap="word", role="body")
                widget.insert("1.0", value)
            else:
                var = tk.StringVar(value=value)
                choices = {
                    "decision": ("پذیرش", "عدم پذیرش", "تداوم همکاری", "نیازمند بررسی بیشتر"),
                    "reliance_decision": ("اتکا", "عدم اتکا", "نیازمند آزمون اثربخشی عملیاتی"),
                    "approval_decision": ("تأیید", "تأیید مشروط", "اعاده برای اصلاح"),
                }.get(field_key)
                if choices:
                    widget = ttk.Combobox(form, textvariable=var, values=choices, state="readonly")
                else:
                    widget = ttk.Entry(form, textvariable=var)
                self.vars[section_key][field_key] = var
            widget.grid(row=row * 2 + 1, column=0, sticky="ew", padx=8, pady=(0, 5))
            self.widgets[section_key][field_key] = (widget, bool(multiline))
        form.columnconfigure(0, weight=1)
        actions = ttk.Frame(form)
        actions.grid(row=len(fields) * 2, column=0, sticky="ew", padx=8, pady=14)
        ttk.Button(actions, text="ذخیره این بخش",
                   command=lambda key=section_key: self._save_section(key)).pack(side="right")
        if self.on_history:
            ttk.Button(actions, text="تاریخچه این بخش",
                       command=lambda key=section_key, label=section_title: self.on_history(key, label)).pack(side="right", padx=8)

        # Tkinter does not automatically route mouse-wheel events from child
        # widgets to their containing Canvas. Bind scrolling to the Canvas and
        # every descendant so the user can scroll while the pointer is over
        # labels, entries, text boxes, or buttons.
        self._saved_payloads[section_key] = self._payload(section_key)

        self._bind_mousewheel_tree(outer, canvas)
        canvas.bind("<Enter>", lambda _event, c=canvas: c.focus_set(), add="+")

    @staticmethod
    def _bind_mousewheel_tree(widget, canvas):
        def on_mousewheel(event):
            if getattr(event, "num", None) == 4:
                units = -3
            elif getattr(event, "num", None) == 5:
                units = 3
            else:
                delta = getattr(event, "delta", 0)
                if not delta:
                    return "break"
                # Windows commonly reports multiples of 120; support smaller
                # deltas too, without turning a wheel tick into a no-op.
                units = int(-delta / 120)
                if units == 0:
                    units = -1 if delta > 0 else 1
            canvas.yview_scroll(units, "units")
            return "break"

        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(sequence, on_mousewheel, add="+")
        for child in widget.winfo_children():
            IndependentWorkForm._bind_mousewheel_tree(child, canvas)

    def _payload(self, section_key):
        payload = {}
        for field_key, (widget, multiline) in self.widgets[section_key].items():
            payload[field_key] = (widget.get("1.0", "end-1c") if multiline
                                  else self.vars[section_key][field_key].get())
        return payload

    def _active_section_key(self):
        selected = self.notebook.select()
        if not selected:
            return None
        index = self.notebook.index(selected)
        if index < len(self.sections):
            return self.sections[index][0]
        return None

    def _save_active_section(self):
        key = self._active_section_key()
        if key is not None:
            self._save_section(key)

    def _reset_active_section(self):
        key = self._active_section_key()
        if key is None:
            return
        if not messagebox.askyesno("بازنشانی بخش", "تغییرات ذخیره‌نشده این بخش به آخرین نسخه ذخیره‌شده بازگردد؟", parent=self.window):
            return
        saved = self._saved_payloads.get(key, {})
        for field_key, (widget, multiline) in self.widgets[key].items():
            value = str(saved.get(field_key, "") or "")
            if multiline:
                widget.delete("1.0", "end")
                widget.insert("1.0", value)
            else:
                self.vars[key][field_key].set(value)

    def _has_unsaved_changes(self):
        for key in self.widgets:
            if self._payload(key) != self._saved_payloads.get(key, {}):
                return True
        return (self.status_var.get() != self._saved_status or
                self.notes_widget.get("1.0", "end-1c") != self._saved_notes)

    def close(self):
        if self._has_unsaved_changes():
            choice = messagebox.askyesnocancel(
                "تغییرات ذخیره‌نشده",
                "تغییرات ذخیره‌نشده وجود دارد.\nبله: ذخیره اطلاعات مرحله و بستن\nخیر: بستن بدون ذخیره\nلغو: بازگشت به فرم",
                parent=self.window,
            )
            if choice is None:
                return
            if choice:
                # Save each changed section through its own configured callback.
                for key in self.widgets:
                    if self._payload(key) != self._saved_payloads.get(key, {}):
                        if not self._save_section(key):
                            return
                if (self.status_var.get() != self._saved_status or
                        self.notes_widget.get("1.0", "end-1c") != self._saved_notes):
                    if not self._save_stage():
                        return
        self.window.destroy()

    def _save_section(self, section_key):
        try:
            if not self.on_save:
                raise RuntimeError("ذخیره‌سازی برای این فرم تنظیم نشده است.")
            payload = self._payload(section_key)
            self.on_save(section_key, payload)
            self._saved_payloads[section_key] = payload
            self.feedback.configure(text=f"بخش «{section_key}» ذخیره شد.")
            return True
        except Exception as exc:
            messagebox.showerror("ذخیره کاربرگ", str(exc), parent=self.window)
            return False

    def _save_stage(self):
        try:
            if not self.on_save_stage:
                raise RuntimeError("ذخیره وضعیت مرحله تنظیم نشده است.")
            notes = self.notes_widget.get("1.0", "end-1c")
            self.on_save_stage(self.status_var.get(), notes)
            self._saved_status = self.status_var.get()
            self._saved_notes = notes
            self.feedback.configure(text="وضعیت و یادداشت مرحله ذخیره شد.")
            return True
        except Exception as exc:
            messagebox.showerror("ذخیره مرحله", str(exc), parent=self.window)
            return False
