"""Headless tests for the callback-driven Treeview toolbar."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
import ui.views.record_navigation as rn


class FakeWidget:
    def __init__(self, parent=None, **kw):
        self.parent = parent
        self.children = []
        self._tags = ("widget", "class", "toplevel", "all")
        self._class_bindings = {}
        self._text = ""
        self._command = kw.get("command")
        self._states = set()
        self._manager = ""
        self._grid_calls = []
        if parent is not None:
            parent.children.append(self)

    def pack(self, **_kw):
        self._manager = "pack"
    def grid(self, **kw):
        self._manager = "grid"
        self._grid_calls.append(kw)
    def winfo_manager(self): return self._manager
    def grid_size(self): return (2, 2)
    def config(self, **kw): self._text = kw.get("text", self._text)
    configure = config
    def state(self, values):
        for value in values:
            if value.startswith("!"):
                self._states.discard(value[1:])
            else:
                self._states.add(value)
    def bind(self, _seq, _cb, add=None): pass
    def bindtags(self, value=None):
        if value is not None:
            self._tags = tuple(value)
        return self._tags
    def bind_class(self, tag, seq, cb): self._class_bindings[(tag, seq)] = cb
    def winfo_children(self): return list(self.children)


class FakeTree(FakeWidget):
    def __init__(self, parent, items):
        super().__init__(parent)
        self._manager = "pack"
        self.items = list(items)
        self.sel = ()
        self.focused = None

    def get_children(self, _root=""): return tuple(self.items)
    def selection(self): return self.sel
    def selection_set(self, item):
        self.sel = tuple(item) if isinstance(item, (list, tuple)) else (item,)
    def selection_remove(self, items):
        self.sel = tuple(x for x in self.sel if x not in items)
    def focus(self, item=None):
        if item is not None:
            self.focused = item
        return self.focused
    def see(self, _item): pass
    def event_generate(self, seq):
        for tag in self._tags:
            callback = self._class_bindings.get((tag, seq))
            if callback and callback(SimpleNamespace(widget=self)) == "break":
                break


class FakeLabel(FakeWidget): pass
class FakeButton(FakeWidget): pass

class FakeEntry(FakeWidget):
    def winfo_class(self): return "TEntry"


class ToolbarNavigationTests(unittest.TestCase):
    def setUp(self):
        self.patches = [
            patch.object(rn.ttk, "Frame", FakeWidget),
            patch.object(rn.ttk, "Label", FakeLabel),
            patch.object(rn.ttk, "Button", FakeButton),
        ]
        for item in self.patches:
            item.start()
        self.addCleanup(self._stop_patches)
        self.parent = FakeWidget()
        self.tree = FakeTree(self.parent, ["a", "b", "c"])
        self.owner = rn.RecordNavigationMixin()
        self.allowed = {"value": True}
        self.owner.add_record_navigation(
            self.parent, self.tree,
            before_navigate=lambda: self.allowed["value"],
            label="رکورد",
        )
        self.private_tag = self.tree.bindtags()[0]

    def _stop_patches(self):
        for item in reversed(self.patches):
            item.stop()

    def _key(self, sequence):
        callback = self.tree._class_bindings[(self.private_tag, sequence)]
        callback(SimpleNamespace(widget=self.tree))

    def test_denied_selection_restores_previous_record(self):
        self.tree.selection_set("a")
        self.tree.event_generate("<<TreeviewSelect>>")
        self.allowed["value"] = False
        self.tree.selection_set("b")
        self.tree.event_generate("<<TreeviewSelect>>")
        self.assertEqual(self.tree.selection(), ("a",))

    def test_keyboard_navigation_respects_guard(self):
        self.tree.selection_set("a")
        self.tree.event_generate("<<TreeviewSelect>>")
        self.allowed["value"] = False
        self._key("<Alt-Right>")
        self.assertEqual(self.tree.selection(), ("a",))

    def test_keyboard_navigation_moves_when_allowed(self):
        self.tree.selection_set("a")
        self.tree.event_generate("<<TreeviewSelect>>")
        self.allowed["value"] = True
        self._key("<Alt-Right>")
        self.assertEqual(self.tree.selection(), ("b",))

    def test_action_callbacks_respect_unsaved_change_guard(self):
        calls = []
        self.owner.add_record_navigation(
            self.parent, self.tree, on_new=lambda: calls.append("new"),
            before_navigate=lambda: False, label="فرم دارای تغییر",
        )
        toolbar = self.tree._record_toolbar
        new_button = next(child for child in toolbar.children if child._command)
        # The first command button is navigation; locate the button by invoking
        # the toolbar's exposed callback map through the actual button ordering.
        buttons = [child for child in toolbar.children if child._command]
        new_button = buttons[4]
        new_button._command()
        self.assertEqual(calls, [])

    def test_state_management_is_opt_in_for_legacy_forms(self):
        calls = []
        self.owner.add_record_navigation(
            self.parent, self.tree, on_save=lambda: calls.append("save"),
            label="فرم قدیمی",
        )
        self.assertFalse(self.tree._record_toolbar_get_state()["managed"])
        self.assertEqual(self.tree._record_toolbar_get_state()["mode"], None)
        self.tree._record_toolbar_set_state(mode="new", dirty=True)
        self.assertTrue(self.tree._record_toolbar_get_state()["managed"])
        self.assertEqual(self.tree._record_toolbar_get_state()["mode"], "new")


    def test_toolbar_uses_grid_when_parent_already_uses_grid(self):
        parent = FakeWidget()
        tree = FakeTree(parent, ["a"])
        tree._manager = "grid"
        self.owner.add_record_navigation(parent, tree, label="جدول")
        toolbar = tree._record_toolbar
        self.assertEqual(toolbar._manager, "grid")
        self.assertEqual(toolbar._grid_calls[0]["row"], 2)
        self.assertEqual(toolbar._grid_calls[0]["columnspan"], 2)

    def test_toolbar_keeps_pack_when_parent_uses_pack(self):
        parent = FakeWidget()
        tree = FakeTree(parent, ["a"])
        tree._manager = "pack"
        self.owner.add_record_navigation(parent, tree, label="جدول")
        self.assertEqual(tree._record_toolbar._manager, "pack")

    def test_editing_shortcuts_are_not_stolen_from_entry_widgets(self):
        calls = []
        self.owner.add_record_navigation(
            self.parent, self.tree, on_new=lambda: calls.append("new"),
            label="رکورد دوم",
        )
        tag = self.tree.bindtags()[0]
        handler = self.tree._class_bindings[(tag, "<Control-n>")]
        handler(SimpleNamespace(widget=FakeEntry()))
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
