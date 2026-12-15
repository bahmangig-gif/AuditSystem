"""Context-aware, Windows-friendly keyboard shortcuts for the AuditPro shell."""

import tkinter as tk
from tkinter import ttk


def _widget_class(widget):
    try:
        return widget.winfo_class()
    except Exception:
        return ""


def _select_all(widget):
    kind = _widget_class(widget)
    try:
        if kind in ("Entry", "TEntry", "TCombobox", "Combobox", "Spinbox"):
            widget.selection_range(0, "end")
            widget.icursor("end")
            return True
        if kind in ("Text",):
            widget.tag_add("sel", "1.0", "end-1c")
            widget.mark_set("insert", "1.0")
            widget.see("insert")
            return True
        if kind == "Treeview":
            def collect(parent=""):
                result = []
                for item in widget.get_children(parent):
                    result.append(item)
                    result.extend(collect(item))
                return result
            children = collect()
            if children:
                widget.selection_set(children)
                widget.focus(children[0])
                widget.see(children[0])
            return True
        if kind == "Listbox":
            widget.selection_set(0, "end")
            return True
    except Exception:
        return False
    return False


def _copy(widget, root):
    kind = _widget_class(widget)
    try:
        if kind in ("Entry", "TEntry", "TCombobox", "Combobox", "Spinbox", "Text"):
            widget.event_generate("<<Copy>>")
            return True
        if kind == "Treeview":
            rows = []
            for item in widget.selection():
                values = widget.item(item, "values")
                if values:
                    rows.append("\t".join(str(value) for value in values))
            if rows:
                root.clipboard_clear()
                root.clipboard_append("\n".join(rows))
                return True
        if kind == "Listbox":
            values = [widget.get(i) for i in widget.curselection()]
            if values:
                root.clipboard_clear()
                root.clipboard_append("\n".join(map(str, values)))
                return True
    except Exception:
        return False
    return False


def _cut(widget):
    if _widget_class(widget) in ("Entry", "TEntry", "TCombobox", "Combobox", "Spinbox", "Text"):
        try:
            widget.event_generate("<<Cut>>")
            return True
        except Exception:
            return False
    return False


def _paste(widget):
    if _widget_class(widget) in ("Entry", "TEntry", "TCombobox", "Combobox", "Spinbox", "Text"):
        try:
            widget.event_generate("<<Paste>>")
            return True
        except Exception:
            return False
    return False


def _undo(widget, redo=False):
    if _widget_class(widget) == "Text":
        try:
            widget.edit_redo() if redo else widget.edit_undo()
            return True
        except (tk.TclError, AttributeError):
            return True  # A non-undoable Text widget should not trigger another action.
    return False


def install_keyboard_shortcuts(app):
    """Install shortcuts without stealing native behavior from unsupported widgets."""
    root = app.root

    def focused():
        try:
            return root.focus_get()
        except Exception:
            return None

    def bind(sequence, callback):
        root.bind_all(sequence, callback, add="+")

    def editing(action):
        def handler(_event=None):
            widget = focused()
            if widget is None:
                return None
            handled = action(widget)
            return "break" if handled else None
        return handler

    bind("<Control-a>", editing(_select_all))
    bind("<Control-c>", editing(lambda widget: _copy(widget, root)))
    bind("<Control-x>", editing(_cut))
    bind("<Control-v>", editing(_paste))
    bind("<Control-z>", editing(lambda widget: _undo(widget, False)))
    bind("<Control-y>", editing(lambda widget: _undo(widget, True)))

    def focus_search(_event=None):
        widget = focused()
        if widget is not None and _widget_class(widget) in (
            "Entry", "TEntry", "TCombobox", "Combobox", "Spinbox", "Text",
        ):
            return None
        return app._focus_navigation_search()

    bind("<Control-f>", focus_search)
    bind("<Control-Tab>", lambda _e: app._navigate_adjacent_workspace_next())
    bind("<Control-Shift-Tab>", lambda _e: app._navigate_adjacent_workspace_prev())
    bind("<F1>", lambda _e: app.open_help_center())
    bind("<F5>", lambda _e: app._refresh_active_workspace_shortcut())
    bind("<Control-s>", lambda _e: app._save_active_workspace_shortcut())
    bind("<Control-p>", lambda _e: app._print_active_workspace_shortcut())
    bind("<Control-n>", lambda _e: app._new_item_shortcut())

    return True
