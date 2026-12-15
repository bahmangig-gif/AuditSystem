"""Lightweight, reusable docking/splitting for sibling Tk workspace frames."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk


class WorkspaceDockingManager:
    """Show one workspace or two workspaces in a resizable split view.

    Frames must share the same Tk parent. This avoids reparenting widgets (which
    Tk does not support) and keeps every existing module instance intact.
    """
    def __init__(self, host, pages, on_change=None):
        self.host = host
        self.pages = pages
        self.on_change = on_change
        self.active_title = None
        self.split_state = None
        self._drag_origin = None
        self.sash = tk.Frame(host, bg="#9AA8B5", cursor="sb_h_double_arrow")
        self.sash.bind("<ButtonPress-1>", self._start_drag)
        self.sash.bind("<B1-Motion>", self._drag)
        self._hide_all()

    def _hide_all(self):
        for frame in self.pages.values():
            try:
                frame.grid_remove()
            except tk.TclError:
                pass
        self.sash.grid_remove()

    def show(self, title):
        if title not in self.pages:
            return
        if self.split_state and title not in (self.split_state["first"], self.split_state["second"]):
            self.split_state = None
        self.active_title = title
        if self.split_state:
            self._render_split()
        else:
            self._hide_all()
            self.pages[title].grid(row=0, column=0, sticky="nsew")
            self.host.rowconfigure(0, weight=1)
            self.host.columnconfigure(0, weight=1)
        self._notify()

    def split(self, other_title, orientation="vertical"):
        if not self.active_title or other_title not in self.pages or other_title == self.active_title:
            return False
        if orientation not in ("vertical", "horizontal"):
            orientation = "vertical"
        self.split_state = {"first": self.active_title, "second": other_title,
                            "orientation": orientation, "ratio": 0.5}
        self._render_split()
        self._notify()
        return True

    def unsplit(self, keep=None):
        if not self.split_state:
            return
        chosen = keep if keep in self.pages else self.active_title or self.split_state["first"]
        self.split_state = None
        self.active_title = chosen
        self.show(chosen)

    def _render_split(self):
        if not self.split_state:
            return
        self._hide_all()
        state = self.split_state
        first, second = self.pages[state["first"]], self.pages[state["second"]]
        ratio = max(0.2, min(0.8, float(state.get("ratio", 0.5))))
        if state["orientation"] == "vertical":
            self.host.rowconfigure(0, weight=1)
            self.host.columnconfigure(0, weight=round(ratio * 100))
            self.host.columnconfigure(1, weight=0)
            self.host.columnconfigure(2, weight=round((1-ratio) * 100))
            first.grid(row=0, column=0, sticky="nsew")
            self.sash.configure(cursor="sb_h_double_arrow", width=7, height=1)
            self.sash.grid(row=0, column=1, sticky="ns")
            second.grid(row=0, column=2, sticky="nsew")
        else:
            self.host.columnconfigure(0, weight=1)
            self.host.rowconfigure(0, weight=round(ratio * 100))
            self.host.rowconfigure(1, weight=0)
            self.host.rowconfigure(2, weight=round((1-ratio) * 100))
            first.grid(row=0, column=0, sticky="nsew")
            self.sash.configure(cursor="sb_v_double_arrow", width=1, height=7)
            self.sash.grid(row=1, column=0, sticky="ew")
            second.grid(row=2, column=0, sticky="nsew")

    def _start_drag(self, event):
        self._drag_origin = (event.x_root, event.y_root, self.split_state.get("ratio", .5)) if self.split_state else None

    def _drag(self, event):
        if not self._drag_origin or not self.split_state:
            return
        x0, y0, ratio0 = self._drag_origin
        vertical = self.split_state["orientation"] == "vertical"
        extent = self.host.winfo_width() if vertical else self.host.winfo_height()
        delta = (event.x_root - x0) if vertical else (event.y_root - y0)
        if extent > 1:
            self.split_state["ratio"] = max(.2, min(.8, ratio0 + delta / extent))
            self._render_split()

    def snapshot(self):
        return dict(self.split_state) if self.split_state else None

    def restore(self, state):
        if not isinstance(state, dict):
            return
        first, second = state.get("first"), state.get("second")
        if first not in self.pages or second not in self.pages or first == second:
            return
        orientation = state.get("orientation", "vertical")
        if orientation not in ("vertical", "horizontal"):
            orientation = "vertical"
        try:
            ratio = max(.2, min(.8, float(state.get("ratio", .5))))
        except (TypeError, ValueError):
            ratio = .5
        self.active_title = first
        self.split_state = {"first": first, "second": second, "orientation": orientation, "ratio": ratio}
        self._render_split()
        self._notify()

    def _notify(self):
        if self.on_change:
            self.on_change(self.snapshot())
