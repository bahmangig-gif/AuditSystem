"""Mouse-driven layout editing for grid-managed form controls.

The editor deliberately limits direct manipulation to widgets managed by Tk's
Grid geometry manager. Pack/place-managed widgets are left untouched so an
edit cannot silently corrupt unrelated layouts or form validation.
"""
from __future__ import annotations

import json
from pathlib import Path


def load_form_layouts(path):
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    if not isinstance(payload, dict) or payload.get("version") not in (1, 2):
        return {}
    forms = payload.get("forms", {})
    return forms if isinstance(forms, dict) else {}


def save_form_layouts(path, forms):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(
        json.dumps({"version": 2, "forms": forms}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(target)


def normalize_grid_info(info):
    """Keep only safe, portable Grid options supported by Tk widgets."""
    result = {}
    for key in ("row", "column", "rowspan", "columnspan", "ipadx", "ipady", "padx", "pady", "sticky"):
        if key not in info:
            continue
        value = info[key]
        if key == "sticky":
            result[key] = str(value)
        elif isinstance(value, (tuple, list)):
            result[key] = list(value)
        else:
            try:
                result[key] = int(value)
            except (TypeError, ValueError):
                continue
    result["rowspan"] = max(1, int(result.get("rowspan", 1)))
    result["columnspan"] = max(1, int(result.get("columnspan", 1)))
    result["row"] = max(0, int(result.get("row", 0)))
    result["column"] = max(0, int(result.get("column", 0)))
    return result


class FormLayoutEditor:
    """Toggleable drag editor for Grid-managed controls in one workspace."""

    def __init__(self, container, form_key, settings_path):
        self.container = container
        self.form_key = str(form_key)
        self.settings_path = Path(settings_path)
        self.enabled = False
        self._bindings = []
        self._widgets = {}
        self._containers = {str(container): container}
        self._drag = None
        self.selected_widget = None
        self._discover()
        originals = getattr(container, "_audit_form_original_layouts", None)
        if not isinstance(originals, dict):
            originals = {}
            setattr(container, "_audit_form_original_layouts", originals)
        if self.form_key not in originals:
            originals[self.form_key] = self._snapshot()
        self._original = originals[self.form_key]
        originals_meta = getattr(container, "_audit_form_original_meta", None)
        if not isinstance(originals_meta, dict):
            originals_meta = {}
            setattr(container, "_audit_form_original_meta", originals_meta)
        if self.form_key not in originals_meta:
            originals_meta[self.form_key] = self._snapshot_metadata()
        self._original_meta = originals_meta[self.form_key]
        self.restore()

    def _discover(self):
        def walk(parent):
            try:
                children = parent.winfo_children()
            except Exception:
                return
            for child in children:
                self._containers[str(child)] = child
                try:
                    if child.winfo_manager() == "grid":
                        self._widgets[str(child)] = child
                except Exception:
                    pass
                walk(child)
        walk(self.container)

    @property
    def editable_count(self):
        return len(self._widgets)

    def _snapshot_metadata(self):
        meta = {"dimensions": {}, "columns": [], "groups": []}
        for key, widget in self._widgets.items():
            try:
                dimensions = {}
                for option in ("width", "height"):
                    value = widget.cget(option)
                    if value not in (None, "", 0, "0"):
                        dimensions[option] = int(value)
                if dimensions:
                    meta["dimensions"][key] = dimensions
                if "labelframe" in str(widget.winfo_class()).lower():
                    title = str(widget.cget("text"))
                    meta["groups"].append({"widget": key, "title": title})
            except Exception:
                continue
        seen = set()
        for widget in self._widgets.values():
            try:
                parent = widget.master
                col = int(widget.grid_info().get("column", 0))
                identity = (str(parent), col)
                if identity in seen:
                    continue
                seen.add(identity)
                cfg = parent.grid_columnconfigure(col)
                minsize = int(cfg.get("minsize", 0) or 0)
                weight = int(cfg.get("weight", 0) or 0)
                meta["columns"].append({"parent": str(parent), "column": col, "minsize": minsize, "weight": weight})
            except Exception:
                continue
        return meta

    def _apply_metadata(self, meta):
        if not isinstance(meta, dict):
            return
        for widget_key, dimensions in meta.get("dimensions", {}).items():
            widget = self._widgets.get(widget_key)
            if widget is None:
                continue
            try:
                safe = {k: int(v) for k, v in dimensions.items() if k in ("width", "height")}
                if safe:
                    widget.configure(**safe)
            except Exception:
                continue
        for item in meta.get("columns", []):
            parent = self._containers.get(item.get("parent"))
            if parent is None:
                continue
            try:
                parent.grid_columnconfigure(
                    int(item["column"]),
                    minsize=max(0, int(item.get("minsize", 0))),
                    weight=max(0, int(item.get("weight", 0))),
                )
            except Exception:
                continue
        for item in meta.get("groups", []):
            widget = self._widgets.get(item.get("widget"))
            if widget is None:
                continue
            try:
                if "labelframe" in str(widget.winfo_class()).lower():
                    widget.configure(text=str(item.get("title", ""))[:80])
            except Exception:
                continue

    def restore(self):
        saved = load_form_layouts(self.settings_path).get(self.form_key, {})
        restored = 0
        meta = saved.get("__meta__", {}) if isinstance(saved, dict) else {}
        for widget_key, info in saved.items():
            widget = self._widgets.get(widget_key)
            if widget is None or not isinstance(info, dict):
                continue
            try:
                widget.grid_configure(**normalize_grid_info(info))
                restored += 1
            except Exception:
                continue
        self._apply_metadata(meta)
        return restored

    def _snapshot(self):
        result = {}
        for key, widget in self._widgets.items():
            try:
                if widget.winfo_exists() and widget.winfo_manager() == "grid":
                    result[key] = normalize_grid_info(widget.grid_info())
            except Exception:
                continue
        return result

    def save(self):
        forms = load_form_layouts(self.settings_path)
        record = self._snapshot()
        record["__meta__"] = self._snapshot_metadata()
        forms[self.form_key] = record
        save_form_layouts(self.settings_path, forms)
        return len(record) - 1

    def adjust_selected(self, *, width=None, height=None, padx=None, pady=None, ipadx=None, ipady=None):
        """Adjust a selected Grid control without changing its command or validation."""
        widget = self.selected_widget
        if widget is None or str(widget) not in self._widgets:
            return False
        grid_options = {}
        for name, value in (("padx", padx), ("pady", pady), ("ipadx", ipadx), ("ipady", ipady)):
            if value is not None:
                grid_options[name] = max(0, min(80, int(value)))
        widget_options = {}
        for name, value in (("width", width), ("height", height)):
            if value is not None:
                widget_options[name] = max(1, min(240, int(value)))
        try:
            if grid_options:
                widget.grid_configure(**grid_options)
            if widget_options:
                widget.configure(**widget_options)
            self.container.update_idletasks()
            return True
        except Exception:
            return False

    def set_selected_column_width(self, pixels):
        """Set the minimum pixel width of the selected control's grid column."""
        widget = self.selected_widget
        if widget is None:
            return False
        try:
            column = int(widget.grid_info().get("column", 0))
            widget.master.grid_columnconfigure(column, minsize=max(20, min(1600, int(pixels))))
            self.container.update_idletasks()
            return True
        except Exception:
            return False

    def move_selected(self, direction):
        """Move selected control one grid cell while retaining its spans and options."""
        widget = self.selected_widget
        if widget is None:
            return False
        try:
            info = normalize_grid_info(widget.grid_info())
            old_row, old_col = info["row"], info["column"]
            row, col = old_row, old_col
            if direction == "up": row = max(0, row - 1)
            elif direction == "down": row += 1
            elif direction == "left": col = max(0, col - 1)
            elif direction == "right": col += 1
            else: return False
            # Swap with a control occupying the destination cell rather than
            # stacking controls and hiding one beneath another.
            occupant = None
            for candidate in self._widgets.values():
                if candidate is widget or candidate.master is not widget.master:
                    continue
                try:
                    other = normalize_grid_info(candidate.grid_info())
                    if other["row"] == row and other["column"] == col:
                        occupant = candidate
                        break
                except Exception:
                    continue
            if occupant is not None:
                occupant.grid_configure(row=old_row, column=old_col)
            widget.grid_configure(row=row, column=col)
            self.container.update_idletasks()
            self.save()
            return True
        except Exception:
            return False

    def rename_selected_group(self, title):
        """Rename the selected control's containing LabelFrame, if one exists."""
        widget = self.selected_widget
        if widget is None:
            return False
        parent = widget.master
        try:
            if "labelframe" not in str(parent.winfo_class()).lower():
                return False
            parent.configure(text=str(title).strip()[:80])
            self.save()
            return True
        except Exception:
            return False

    def enable(self):
        if self.enabled:
            return self.editable_count
        self.enabled = True
        for widget in self._widgets.values():
            try:
                press_id = widget.bind("<ButtonPress-1>", lambda event, w=widget: self._begin_drag(event, w), add="+")
                motion_id = widget.bind("<B1-Motion>", lambda event, w=widget: self._drag_widget(event, w), add="+")
                release_id = widget.bind("<ButtonRelease-1>", self._end_drag, add="+")
                self._bindings.extend((widget, sequence, funcid) for sequence, funcid in (
                    ("<ButtonPress-1>", press_id), ("<B1-Motion>", motion_id), ("<ButtonRelease-1>", release_id)
                ) if funcid)
                try:
                    widget.configure(cursor="fleur")
                except Exception:
                    pass
            except Exception:
                continue
        return self.editable_count

    def disable(self):
        for widget, sequence, funcid in self._bindings:
            try:
                widget.unbind(sequence, funcid)
                widget.configure(cursor="")
            except Exception:
                pass
        self._bindings.clear()
        self._drag = None
        self.enabled = False

    def _begin_drag(self, event, widget):
        if not self.enabled:
            return None
        try:
            info = normalize_grid_info(widget.grid_info())
            parent = widget.master
            px = event.x_root - parent.winfo_rootx()
            py = event.y_root - parent.winfo_rooty()
            start_col, start_row = parent.grid_location(px, py)
            self.selected_widget = widget
            self._drag = {
                "widget": widget, "parent": parent, "start_col": start_col,
                "start_row": start_row, "start_info": info,
                "start_x": event.x_root, "start_y": event.y_root,
            }
        except Exception:
            self._drag = None
        return "break"

    def _drag_widget(self, event, widget):
        state = self._drag
        if not self.enabled or not state or state["widget"] is not widget:
            return None
        if abs(event.x_root - state["start_x"]) + abs(event.y_root - state["start_y"]) < 8:
            return None
        try:
            parent = state["parent"]
            px = event.x_root - parent.winfo_rootx()
            py = event.y_root - parent.winfo_rooty()
            col, row = parent.grid_location(max(0, px), max(0, py))
            info = dict(state["start_info"])
            # Shift + drag changes the grid span; ordinary drag moves the control.
            if event.state & 0x0001:
                info["columnspan"] = max(1, min(12, state["start_info"]["columnspan"] + col - state["start_col"]))
                info["rowspan"] = max(1, min(12, state["start_info"]["rowspan"] + row - state["start_row"]))
            else:
                info["column"] = max(0, col)
                info["row"] = max(0, row)
            widget.grid_configure(**info)
            self.container.update_idletasks()
        except Exception:
            return None
        return "break"

    def _end_drag(self, _event=None):
        if self._drag is not None:
            self._drag = None
            if self.enabled:
                self.save()
        return None

    def reset(self):
        """Restore the in-memory original layout and remove saved overrides."""
        self.disable()
        for key, info in self._original.items():
            widget = self._widgets.get(key)
            if widget is not None:
                try:
                    widget.grid_configure(**normalize_grid_info(info))
                except Exception:
                    pass
        self._apply_metadata(self._original_meta)
        forms = load_form_layouts(self.settings_path)
        forms.pop(self.form_key, None)
        save_form_layouts(self.settings_path, forms)

    def close(self):
        self.disable()
        try:
            self.save()
        except Exception:
            pass
