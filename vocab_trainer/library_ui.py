"""Vocabulary management, dictionary, and history views."""
import csv
import threading
import tkinter as tk
from datetime import date
from pathlib import Path
from queue import Queue
from tkinter import filedialog, messagebox, ttk

from . import dictionary
from .learning import MODES


class LibraryPages:
    # ---------------- افزودن لغت ----------------
    def sources(self):
        seen = {}
        for w in self.words:
            src = w.get("source", "").strip()
            if src:
                seen.setdefault(src.lower(), src)
        return sorted(seen.values(), key=str.lower)

    def canonical_source(self, src):
        """اگه رفرنس از قبل هست (با هر حروف بزرگ/کوچک)، همون اسم قبلی رو برمی‌گردونه."""
        src = src.strip()
        for known in self.sources():
            if known.lower() == src.lower():
                return known
        return src

    def update_src_info(self):
        src = self.canonical_source(self.f_src.get())
        n = sum(1 for w in self.words if w.get("source", "").lower() == src.lower())
        if not src:
            text = ""
        elif n:
            text = f"📖 {n} لغت تا الان از این رفرنس ثبت شده"
        else:
            text = "✨ رفرنس جدید"
        self.src_info.config(text=text)

    def refresh_src(self):
        self.f_src.config(values=self.sources())
        self.update_src_info()

    def add_entry(self, en, fa, example, source):
        if not en or not fa:
            return "empty"
        if en.lower() in {w["en"].lower() for w in self.words}:
            return "dup"
        today = date.today().isoformat()
        extras = dict(zip(dictionary.FIELDS, dictionary.STARTER_DATA.get(en.casefold(), ())))
        if en == getattr(self, "suggested_term", None):
            extras.update(self.suggested)
        self.words.append({**extras, "en": en, "fa": fa, "example": example, "source": source,
                           "added": today, "level": 0, "next_review": today})
        return "ok"

    def page_add(self):
        t, m = self.t, self.main
        self.heading("افزودن لغت")
        self.status = tk.Label(m, text="", wraplength=500, bg=t["bg"], fg=t["good"], font=(self.ui_font, 11))
        self.status.pack(side="bottom", pady=4)
        cols = tk.Frame(m, bg=t["bg"])
        cols.pack(fill="both", expand=True, pady=12)
        left, right = self.card(cols), self.card(cols)
        self.pair_panels(cols, left, right)

        def field(label, justify="left"):
            tk.Label(left, text=label, bg=t["card"], fg=t["muted"], font=(self.ui_font, 10),
                     anchor="e").pack(fill="x", padx=18, pady=(12, 0))
            e = self.entry_widget(left, justify=justify)
            e.pack(fill="x", padx=18, ipady=5)
            return e

        tk.Label(left, text="رفرنس (از لیست انتخاب کن یا اسم جدید بنویس)",
                 bg=t["card"], fg=t["muted"], font=(self.ui_font, 10),
                 anchor="e").pack(fill="x", padx=18, pady=(12, 0))
        self.f_src = ttk.Combobox(left, values=self.sources(), font=(self.ui_font, 13))
        self.f_src.pack(fill="x", padx=18, ipady=4)
        self.f_src.set(self.last_source)
        self.f_src.bind("<<ComboboxSelected>>", lambda _e: self.update_src_info())
        self.f_src.bind("<KeyRelease>", lambda _e: self.update_src_info())
        self.src_info = tk.Label(left, text="", bg=t["card"], fg=t["accent"],
                                 font=(self.ui_font, 10), anchor="e")
        self.src_info.pack(fill="x", padx=18, pady=(4, 0))
        self.f_en = field("لغت انگلیسی")
        self.f_en.bind("<FocusOut>", self.suggest_local)
        self.f_en.bind("<Return>", self.suggest_local)
        self.f_fa = field("معنی فارسی", "right")
        if self.rtl_fix:  # Entry جهت راست‌به‌چپ را رعایت نمی‌کند؛ پیش‌نمایش درست را نشان می‌دهیم
            self.fa_preview = tk.Label(left, text="", bg=t["card"], fg=t["accent"],
                                       font=(self.ui_font, 12), anchor="e")
            self.fa_preview.pack(fill="x", padx=18)
            self.f_fa.bind("<KeyRelease>",
                           lambda _e: self.fa_preview.config(text=self.f_fa.get()))
        self.f_ex = field("جمله‌ی نمونه (اختیاری)")
        self.f_src.bind("<Return>", lambda _e: self.f_en.focus_set())
        for e in (self.f_fa, self.f_ex):
            e.bind("<Return>", lambda _e: self.add_one())
        actions = tk.Frame(left, bg=t["card"])
        actions.pack(pady=14)
        self.button(actions, "افزودن", self.add_one).pack(side="right", padx=3)
        self.button(actions, "واژه‌نامه", self.dictionary_dialog, "ghost").pack(side="right", padx=3)
        self.button(actions, "🔊", lambda: self.pronounce(self.f_en.get().strip()), "ghost").pack(side="right")
        self.suggested = {}
        self.suggested_term = None
        self.update_src_info()
        self.f_en.focus_set()

        tk.Label(right, text="ثبت دسته‌ای  (هر خط:  word = معنی | جمله)",
                 bg=t["card"], fg=t["muted"], font=(self.ui_font, 10),
                 anchor="e").pack(fill="x", padx=18, pady=(12, 4))
        self.bulk = tk.Text(right, height=10, width=18, font=(self.ui_font, 12), bg=t["bg"], fg=t["fg"],
                            insertbackground=t["fg"], relief="flat",
                            highlightthickness=1, highlightbackground=t["border"],
                            highlightcolor=t["accent"], wrap="word")
        self.bulk.pack(fill="both", expand=True, padx=18)
        row = tk.Frame(right, bg=t["card"])
        row.pack(pady=14)
        self.button(row, "ثبت همه", self.bulk_add).pack(side="left", padx=5)
        self.button(row, "📂 از CSV", self.import_csv, "ghost").pack(side="left", padx=5)

    def suggest_local(self, event=None):
        if self.current_page != "add":
            return
        term = self.f_en.get().strip()
        data = dictionary.local(term, self.store) if term else {}
        for key, entry in (("fa", self.f_fa), ("example", self.f_ex)):
            if not entry.get() or entry.get() == self.suggested.get(key):
                entry.delete(0, "end")
                entry.insert(0, data.get(key, ""))
        self.suggested = data
        self.suggested_term = term
        if self.rtl_fix:
            self.fa_preview.config(text=self.f_fa.get())
        if event and event.keysym == "Return":
            self.f_fa.focus_set()

    def dictionary_dialog(self, word=None):
        term = word["en"] if word else self.f_en.get().strip()
        if not term:
            self.say_status("اول لغت انگلیسی را بنویس", False)
            return
        key = term.casefold()
        data = dictionary.local(term, self.store)
        if word:
            data.update(word)
        else:
            for field, entry in (("fa", self.f_fa), ("example", self.f_ex)):
                if entry.get():
                    data[field] = entry.get()
        t = self.t
        dialog = tk.Toplevel(self)
        dialog.title(term)
        dialog.configure(bg=t["card"])
        dialog.transient(self)
        dialog.grab_set()
        self.button(dialog, f"🔊  {term}", lambda: self.pronounce(term), "ghost").pack(pady=8)
        fields = {}
        for name, title in dictionary.FIELDS.items():
            row = tk.Frame(dialog, bg=t["card"])
            row.pack(fill="x", padx=16, pady=4)
            tk.Label(row, text=title, width=16, anchor="e", bg=t["card"], fg=t["fg"],
                     font=(self.ui_font, 11)).pack(side="right")
            entry = self.entry_widget(row, justify="right" if name == "fa" else "left", width=42)
            entry.pack(fill="x", expand=True, ipady=4)
            entry.insert(0, data.get(name, ""))
            fields[name] = entry
        status = tk.Label(dialog, bg=t["card"], fg=t["muted"], font=(self.ui_font, 10),
                          text="جستجوی آنلاین فقط لغت را به DictionaryAPI و MyMemory می‌فرستد.")
        status.pack(pady=6)
        actions = tk.Frame(dialog, bg=t["card"])
        actions.pack(pady=10)

        def search():
            button.configure(state="disabled")
            status.configure(text="در حال جستجو…")
            results = Queue()

            def worker():
                try:
                    results.put(dictionary.online(term))
                except Exception:
                    results.put({})

            def poll():
                if not dialog.winfo_exists():
                    return
                if results.empty():
                    self.after(100, poll)
                    return
                result = results.get()
                button.configure(state="normal")
                status.configure(text="پیشنهادها را بررسی کن" if result else "نتیجه‌ای پیدا نشد یا اتصال برقرار نیست")
                for name, value in result.items():
                    if not fields[name].get():
                        fields[name].insert(0, value)
                if result:
                    cached = {k: v for k, v in self.store.lookup(key).items() if v}
                    self.store.cache(key, {**result, **cached})

            threading.Thread(target=worker, daemon=True).start()
            poll()

        def apply_fields():
            values = {k: entry.get().strip() for k, entry in fields.items()}
            if word and not values["fa"]:
                status.configure(text="معنی فارسی لازم است")
                return
            self.store.cache(key, values)
            if word:
                word.update(values)
                self.store.update([word])
                self.end_session()
                self.fill_tree()
            else:
                for entry in (self.f_fa, self.f_ex):
                    entry.delete(0, "end")
                self.suggest_local()
            dialog.destroy()

        button = self.button(actions, "جستجوی آنلاین", search, "ghost")
        button.pack(side="left", padx=8)
        self.button(actions, "ذخیره و اعمال", apply_fields).pack(side="right")

    def say_status(self, text, ok=True):
        self.status.config(text=text, fg=self.t["good"] if ok else self.t["bad"])

    def add_one(self):
        self.suggest_local()
        src = self.canonical_source(self.f_src.get())
        self.last_source = src
        self.f_src.set(src)
        r = self.add_entry(self.f_en.get().strip(), self.f_fa.get().strip(),
                           self.f_ex.get().strip(), src)
        if r == "empty":
            self.say_status("لغت و معنی هر دو لازمه", False)
        elif r == "dup":
            self.say_status("این لغت قبلاً ثبت شده", False)
        else:
            self.store.add_new(self.words)
            self.refresh_src()
            self.check_badges()
            self.suggested = {}
            self.say_status(f"✅ اضافه شد: {self.f_en.get().strip()}")
            for e in (self.f_en, self.f_fa, self.f_ex):
                e.delete(0, "end")
            if self.rtl_fix:
                self.fa_preview.config(text="")
            self.f_en.focus_set()

    def tally(self, results):
        added, dups, bad = (results.count(x) for x in ("ok", "dup", "bad"))
        if added:
            self.store.add_new(self.words)
            if self.current_page == "add":
                self.refresh_src()
            self.check_badges()
        self.say_status(f"✅ {added} اضافه شد   |   {dups} تکراری   |   {bad} نامعتبر",
                        bad == 0)
        return bad

    def bulk_add(self):
        src = self.canonical_source(self.f_src.get())
        results = []
        for line in self.bulk.get("1.0", "end").splitlines():
            line = line.strip()
            if not line:
                continue
            if "=" not in line:
                results.append("bad")
                continue
            en, rest = line.split("=", 1)
            fa, _, ex = rest.partition("|")
            r = self.add_entry(en.strip(), fa.strip(), ex.strip(), src)
            results.append("bad" if r == "empty" else r)
        if self.tally(results) == 0:
            self.bulk.delete("1.0", "end")

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        results = []
        with open(path, encoding="utf-8-sig", newline="") as f:
            for i, row in enumerate(csv.reader(f)):
                row = [c.strip() for c in row] + ["", "", "", ""]
                if i == 0 and row[0].lower() in ("en", "word", "english"):
                    continue
                r = self.add_entry(row[0], row[1], row[2], row[3] or Path(path).stem)
                results.append("bad" if r == "empty" else r)
        self.tally(results)

    # ---------------- لیست لغت‌ها ----------------
    def page_words(self):
        t, m = self.t, self.main
        self.heading("لغت‌ها")
        bar = tk.Frame(m, bg=t["bg"])
        bar.pack(fill="x", pady=10)
        self.search = tk.StringVar()
        self.entry_widget(bar, textvariable=self.search).pack(
            side="right", fill="x", expand=True, ipady=6)
        tk.Label(bar, text="🔎", bg=t["bg"], fg=t["fg"]).pack(side="right", padx=6)
        for text, cmd, kind in (("🗑 حذف", self.delete_selected, "bad"),
                                ("↺ ریست", self.reset_selected, "ghost"),
                                ("✏️ ویرایش", self.edit_selected, "ghost")):
            self.button(bar, text, cmd, kind).pack(side="left", padx=3)

        cols = ("en", "fa", "source", "level", "next")
        heads = {"en": "لغت", "fa": "معنی", "source": "رفرنس",
                 "level": "سطح", "next": "مرور بعدی"}
        widths = {"en": 150, "fa": 170, "source": 140, "level": 60, "next": 100}
        wrap = tk.Frame(m, bg=t["bg"])
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings",
                                 selectmode="extended")
        for c in cols:
            self.tree.heading(c, text=self.format_fa(heads[c]), command=lambda c=c: self.sort_by(c))
            self.tree.column(c, width=widths[c],
                             anchor="center" if c in ("level", "next") else "w")
        sb = ttk.Scrollbar(wrap, command=self.tree.yview)
        horizontal = ttk.Scrollbar(wrap, orient="horizontal", command=self.tree.xview)
        horizontal.pack(side="bottom", fill="x")
        self.tree.config(yscrollcommand=sb.set, xscrollcommand=horizontal.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        footer = tk.Frame(m, bg=t["bg"])
        footer.pack(pady=6)
        self.button(footer, "تاریخچهٔ لغت", self.word_history, "ghost").pack(side="right", padx=5)
        self.button(footer, "واژه‌نامه", lambda: self.selected() and
                    self.dictionary_dialog(self.words[self.selected()[0]]), "ghost").pack(side="right")
        self.tree.bind("<Double-1>", lambda _e: self.edit_selected())
        self.sort_col, self.sort_rev = "en", False
        self.fill_tree()
        self.search.trace_add("write", lambda *_: self.fill_tree())

    def sort_by(self, col):
        self.sort_rev = not self.sort_rev if col == self.sort_col else False
        self.sort_col = col
        self.fill_tree()

    def fill_tree(self):
        q = self.search.get().strip().lower()
        rows = [(i, w) for i, w in enumerate(self.words)
                if q in w["en"].lower() or q in w["fa"]
                or q in w.get("source", "").lower()]
        keys = {"en": lambda x: x[1]["en"].lower(), "fa": lambda x: x[1]["fa"],
                "source": lambda x: x[1].get("source", ""),
                "level": lambda x: x[1]["level"],
                "next": lambda x: x[1]["next_review"]}
        rows.sort(key=keys[self.sort_col], reverse=self.sort_rev)
        self.tree.delete(*self.tree.get_children())
        for i, w in rows:
            self.tree.insert("", "end", iid=str(i), values=(
                w["en"], self.format_fa(w["fa"]), self.format_fa(w.get("source", "")), w["level"],
                w["next_review"]))

    def selected(self):
        return [int(i) for i in self.tree.selection()]

    def delete_selected(self):
        idx = self.selected()
        if idx and messagebox.askyesno("حذف", f"{len(idx)} لغت حذف بشه؟"):
            self.store.delete([self.words[i] for i in idx])
            self.end_session()
            for i in sorted(idx, reverse=True):
                del self.words[i]
            self.fill_tree()

    def reset_selected(self):
        selected = [self.words[i] for i in self.selected()]
        for word in selected:
            for field in ("interval", "difficulty", "lapses", "last_review"):
                word.pop(field, None)
            word.update(level=0, next_review=date.today().isoformat())
        self.store.update(selected)
        self.end_session()
        self.fill_tree()

    def word_history(self):
        if not self.selected():
            return
        word = self.words[self.selected()[0]]
        dialog = tk.Toplevel(self)
        dialog.title(word["en"])
        dialog.configure(bg=self.t["bg"])
        info = f"{word['en']}   •   سختی {word.get('difficulty', 5)}/10   •   فراموشی {word.get('lapses', 0)}"
        rows = self.store.history(word)
        if rows:
            success = sum(r[2] != "again" for r in rows)
            info += f"   •   دقت {success / len(rows):.0%}"
        else:
            info += "   •   هنوز مروری ثبت نشده"
        tk.Label(dialog, text=info, font=(self.ui_font, 12), bg=self.t["bg"], fg=self.t["fg"]).pack(pady=10)
        heads = ("زمان", "تمرین", "نتیجه", "نوع", "راهنما", "مرور بعدی")
        table = ttk.Treeview(dialog, columns=heads, show="headings")
        for i, head in enumerate(heads):
            table.heading(head, text=self.format_fa(head))
            table.column(head, width=160 if not i else 105, anchor="center")
        for stamp, mode, rating, practice, hints, due in rows:
            table.insert("", "end", values=(stamp[:16].replace("T", " "), self.format_fa(MODES.get(mode, mode)),
                        rating, self.format_fa("آزاد" if practice else "مرور"), hints, due))
        scroll = ttk.Scrollbar(dialog, command=table.yview)
        scroll.pack(side="right", fill="y")
        table.configure(yscrollcommand=scroll.set)
        table.pack(fill="both", expand=True)

    def edit_selected(self):
        idx = self.selected()
        if idx:
            self.edit_dialog(idx[0])

    def edit_dialog(self, idx):
        t, w = self.t, self.words[idx]
        d = tk.Toplevel(self)
        d.title("ویرایش لغت")
        d.configure(bg=t["bg"])
        d.geometry("420x400")
        d.transient(self)
        d.grab_set()
        ents = {}
        for key, label, j in (("en", "لغت انگلیسی", "left"), ("fa", "معنی فارسی", "right"),
                              ("example", "جمله‌ی نمونه", "left"), ("source", "رفرنس", "left")):
            tk.Label(d, text=label, bg=t["bg"], fg=t["muted"], anchor="e").pack(
                fill="x", padx=20, pady=(10, 0))
            e = self.entry_widget(d, justify=j)
            e.pack(fill="x", padx=20, ipady=5)
            e.insert(0, w.get(key, ""))
            ents[key] = e

        def save():
            en, fa = ents["en"].get().strip(), ents["fa"].get().strip()
            if not en or not fa:
                return
            others = {x["en"].lower() for x in self.words if x is not w}
            if en.lower() in others:
                messagebox.showwarning("تکراری", "این لغت قبلاً ثبت شده", parent=d)
                return
            if en.casefold() != w["en"].casefold():
                for key in dictionary.FIELDS:
                    w.pop(key, None)
            for k, e in ents.items():
                w[k] = e.get().strip()
            self.store.update([w])
            self.end_session()
            d.destroy()
            self.fill_tree()
        self.button(d, "ذخیره", save).pack(pady=18)
