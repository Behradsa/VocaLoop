"""Exercise real Tk widgets with a disposable profile and speech disabled."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from vocab_trainer import gui
from vocab_trainer.storage import Store


class DesktopTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(tmp.name)
        self.store.put("settings", {"sound": False})
        for mock in (patch.object(gui, "Store", return_value=self.store),
                     patch.object(gui, "ALIVE_FILE", Path(tmp.name) / ".gui_alive"),
                     patch.object(gui, "speak")):
            mock.start()
            self.addCleanup(mock.stop)
        try:
            self.app = gui.App()
        except tk.TclError as exc:
            if "display" in str(exc) or "init.tcl" in str(exc):
                self.skipTest(str(exc))
            raise
        self.addCleanup(self.close)
        self.app.withdraw()
        self.errors = []
        self.app.report_callback_exception = lambda kind, value, tb: self.errors.append(value)
        self.app.add_starter()

    def close(self):
        self.app.update_idletasks()
        for timer in self.app.tk.call("after", "info"):
            self.app.after_cancel(timer)
        self.app.destroy()
        self.assertEqual(self.errors, [])

    def test_screens_and_lookup(self):
        app = self.app
        for theme in ("light", "dark"):
            app.cfg["theme"] = theme
            app.build_shell()
            for page, _ in gui.NAV:
                app.show(page)
                app.update()
        app.show("add")
        app.f_en.insert(0, "happy")
        app.suggest_local()
        self.assertEqual(app.f_fa.get(), "خوشحال")
        app.f_fa.delete(0, "end")
        app.f_fa.insert(0, "شاد")
        app.suggest_local()
        self.assertEqual(app.f_fa.get(), "شاد")
        app.show("words")
        app.tree.selection_set("0")
        app.word_history()
        app.update()

    def test_retry_is_bounded(self):
        app = self.app
        app.start_review(mode="recall", limit=1)
        word = app.current
        for _ in range(2):
            app.reveal()
            app.grade("again")
        self.assertEqual(app.stage, "idle")
        self.assertEqual(app.total, 2)
        self.assertEqual(len(self.store.history(word)), 2)
        self.assertEqual(word["interval"], 1)

    def test_hint_and_free_practice(self):
        app = self.app
        app.start_review(mode="recall", limit=1)
        word = app.current
        app.hint()
        app.reveal()
        app.grade("easy")
        self.assertEqual(self.store.history(word)[0][2], "hard")
        before = self.store.words()
        for mode in ("cloze", "type", "listen", "choice"):
            app.start_review(True, mode, limit=1)
            if mode == "choice":
                self.assertIn(app.current["fa"], app.options)
                app.act.winfo_children()[app.options.index(app.current["fa"])].invoke()
            else:
                app.entry.insert(0, app.current["en"])
                app.check()
            self.assertTrue(app.last_ok)
            app.next_card()
        self.assertEqual(self.store.words(), before)

    def test_cached_card_and_library_actions(self):
        app = self.app
        self.store.cache("shore", {"fa": "ساحل", "definition": "The edge of the sea."})
        app.show("add")
        app.f_en.insert(0, "shore")
        app.add_one()
        self.assertEqual(app.f_en.get(), "")
        word = self.store.words()[-1]
        self.assertEqual(word["definition"], "The edge of the sea.")
        app.show("words")
        idx = str(len(app.words) - 1)
        app.tree.selection_set(idx)
        app.edit_selected()
        dialog = app.grab_current()
        fields = [child for child in dialog.winfo_children() if isinstance(child, tk.Entry)]
        fields[1].insert("end", " دریا")
        next(child for child in dialog.winfo_children() if isinstance(child, tk.Button)).invoke()
        self.assertEqual(self.store.words()[-1]["fa"], "ساحل دریا")
        app.tree.selection_set(idx)
        app.reset_selected()
        app.tree.selection_set(idx)
        with patch.object(gui.messagebox, "askyesno", return_value=True):
            app.delete_selected()
        self.assertNotIn(word["id"], [w["id"] for w in self.store.words()])

    def test_dictionary_dialog(self):
        app = self.app
        app.show("add")
        app.f_en.insert(0, "tree")
        app.dictionary_dialog()
        dialog = app.grab_current()
        buttons = [widget for frame in dialog.winfo_children() for widget in frame.winfo_children()
                   if isinstance(widget, tk.Button)]
        with patch.object(gui.dictionary, "online", return_value={"fa": "درخت", "pos": "noun"}):
            buttons[0].invoke()
            for _ in range(20):
                app.after(25)
                app.update()
                if self.store.lookup("tree"):
                    break
            self.assertEqual(self.store.lookup("tree")["fa"], "درخت")
            buttons[1].invoke()
        app.add_one()
        self.assertEqual(self.store.words()[-1]["pos"], "noun")

    def test_timing(self):
        app = self.app
        app.start_review(True, "choice", seconds=30)
        app.show("home")
        self.assertIsNone(app.timer)
        app.start_review(True, "type", seconds=30)
        app.after_cancel(app.timer)
        app.deadline = 0
        app.tick()
        self.assertEqual(app.stage, "idle")
        self.assertIsNone(app.timer)

