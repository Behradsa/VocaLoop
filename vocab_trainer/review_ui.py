"""Review and practice views for the desktop shell."""
import time
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from .learning import MODES, RATINGS, blank, choices, due_words, schedule, session


class ReviewPages:
    # ---------------- صفحه‌ی مرور ----------------
    def page_review(self):
        t, m = self.t, self.main
        head = tk.Frame(m, bg=t["bg"])
        head.pack(fill="x")
        tk.Label(head, text="مرور لغات", font=(self.ui_font, 22, "bold"), bg=t["bg"],
                 fg=t["fg"]).pack(side="right")
        self.clock_label = tk.Label(head, bg=t["bg"], fg=t["bad"], font=(self.ui_font, 13, "bold"))
        self.clock_label.pack(side="right", padx=8)
        self.lbl_counts = tk.Label(head, bg=t["bg"], fg=t["muted"], font=(self.ui_font, 10))
        self.lbl_counts.pack(side="left")
        self.lbl_xp = tk.Label(head, bg=t["bg"], fg=t["accent"], font=(self.ui_font, 11, "bold"))
        self.lbl_xp.pack(side="left", padx=(0, 16))
        self.prog = ttk.Progressbar(m, style="Acc.Horizontal.TProgressbar",
                                    mode="determinate")
        self.prog.pack(fill="x", pady=(14, 0))

        card = self.card(m)
        card.pack(fill="both", expand=True, pady=16)
        # بوم پشت کارت برای انیمیشن جشن (کنفتی)
        self.cv = tk.Canvas(card, bg=t["card"], highlightthickness=0)
        self.cv.place(x=0, y=0, relwidth=1, relheight=1)
        top = tk.Frame(card, bg=t["card"])
        top.pack(fill="x", padx=18, pady=(14, 0))
        self.lbl_tag = tk.Label(top, bg=t["card"], fg=t["muted"], font=(self.ui_font, 11))
        self.lbl_tag.pack(side="right")
        tk.Button(top, text="🔊", command=self.say, relief="flat", bd=0,
                  bg=t["card"], fg=t["fg"], font=(self.ui_font, 14), cursor="hand2",
                  takefocus=0, activebackground=t["card"]).pack(side="left")
        self.lbl_prompt = tk.Label(card, bg=t["card"], fg=t["fg"],
                                   font=(self.ui_font, 34, "bold"), wraplength=560)
        self.lbl_prompt.pack(pady=(16, 6))
        self.lbl_example = tk.Label(card, bg=t["card"], fg=t["muted"],
                                    font=(self.ui_font, 11, "italic"), wraplength=560)
        self.lbl_example.pack()
        self.lbl_answer = tk.Label(card, bg=t["card"], fg=t["accent"],
                                   font=(self.ui_font, 24), wraplength=560)
        self.lbl_answer.pack(pady=(14, 4))
        self.lbl_msg = tk.Label(card, bg=t["card"], fg=t["fg"], font=(self.ui_font, 14, "bold"))
        self.lbl_msg.pack(pady=4)
        self.entry = self.entry_widget(card, justify="center", size=16, width=26)
        self.entry.bind("<Return>", self.check)
        self.act = tk.Frame(card, bg=t["card"])
        self.act.pack(side="bottom", before=top, pady=(6, 14))

        def wrap(event):
            for label in (self.lbl_prompt, self.lbl_example, self.lbl_answer, self.lbl_msg):
                label.configure(wraplength=max(200, event.width - 44))

        card.bind("<Configure>", wrap)

    def hint_text(self):
        if not self.hints:
            return ""
        w, n = self.current, self.hints
        if self.kind in ("type", "listen", "cloze"):
            return w["en"][:n] + "  " + " ".join("_" for _ in w["en"][n:])
        return w["fa"][:n] + " …"

    def render_review(self):
        if self.current_page != "review":
            return
        t, w, st = self.t, self.current, self.stage
        for c in self.act.winfo_children():
            c.destroy()
        self.entry.pack_forget()
        self.lbl_answer.configure(font=(self.ui_font, 24))
        self.lbl_example.config(text="")
        self.lbl_answer.config(text="")
        self.lbl_msg.config(text="", font=(self.ui_font, 14, "bold"))
        self.prog.config(maximum=max(self.session_size, 1), value=self.total)
        self.lbl_counts.config(
            text=f"کل لغات: {len(self.words)}   |   سررسید: {len(due_words(self.words))}")
        self.lbl_xp.config(text=f"⭐ +{self.session_xp} XP")

        def B(text, cmd, kind="primary"):
            self.button(self.act, text, cmd, kind).pack(side="left", padx=6)

        if st == "idle":
            self.lbl_tag.config(text="")
            if self.total:
                pct = round(100 * self.correct / self.total)
                self.lbl_prompt.config(text=self.session_title(pct))
                self.lbl_answer.config(
                    text=f"{self.correct} از {self.total} درست  ({pct}%)")
                self.lbl_msg.config(text=f"⭐ {self.session_xp} XP گرفتی", fg=t["accent"])
            else:
                self.lbl_prompt.config(text="لغتی برای مرور نیست 🎉")
                self.lbl_answer.config(text="لغت جدید اضافه کن یا تمرین آزاد بزن")
            B("شروع مرور", self.start_review)
            B("تمرین آزاد", lambda: self.start_review(practice=True), "ghost")
            B("🏠 خانه", lambda: self.show("home"), "ghost")
            return

        typed = self.kind in ("type", "cloze", "listen")
        self.lbl_tag.config(text=("تمرین آزاد  •  " if self.practice else "") + MODES[self.kind])
        prompt = blank(w) if self.kind == "cloze" else {"type": w["fa"], "listen": "🔊 گوش کن"}.get(self.kind, w["en"])
        self.lbl_prompt.config(text=prompt, font=(self.ui_font, 18 if len(prompt) > 24 else 30, "bold"))
        if self.kind == "recall":
            self.lbl_example.config(text=w.get("example", ""))
        if st == "choice":
            for i, option in enumerate(self.options):
                btn = self.button(self.act, option, lambda value=option: self.finish_typed(value == w["fa"]),
                                  "ghost")
                btn.config(wraplength=185, padx=8)
                btn.grid(row=i // 2, column=i % 2, sticky="ew", padx=4, pady=4)
            return

        if st == "front":
            self.lbl_answer.config(text=self.hint_text())
            B("نمایش معنی  (Space)", self.reveal)
            B("💡 راهنما", self.hint, "ghost")
        elif st == "back":
            self.lbl_answer.config(text=w["fa"])
            details = "  •  ".join(w.get(k, "") for k in ("ipa", "pos", "cefr") if w.get(k))
            self.lbl_msg.config(text=details, fg=t["muted"], font=(self.ui_font, 12))
            if w.get("definition"):
                definition = w["definition"]
                self.lbl_example.config(text=definition[:180] + ("…" if len(definition) > 180 else ""))
            for i, (rating, title, kind) in enumerate(zip(
                    RATINGS, ("دوباره", "سخت", "خوب", "آسان"), ("bad", "ghost", "primary", "good")), 1):
                days = schedule(w, self.effective_rating(rating))["interval"]
                label = f"{title} [{i}]" + ("" if self.practice else f"\n{days} روز")
                btn = self.button(self.act, label, lambda r=rating: self.grade(r), kind)
                btn.config(padx=10, font=(self.ui_font, 11, "bold"))
                btn.pack(side="left", padx=4)
        elif st == "typing":
            self.lbl_answer.config(text=self.hint_text())
            self.entry.pack(before=self.lbl_msg, pady=8, ipady=6)
            self.entry.focus_set()
            B("بررسی", self.check)
            B("💡 راهنما", self.hint, "ghost")
            B("نمی‌دونم", self.give_up, "ghost")
        elif st == "typed":
            ok = self.last_ok
            self.lbl_msg.config(text=f"✅ درسته   ⭐ +{self.last_gain}" if ok
                                else "❌ پاسخ نادرست",
                                fg=t["good"] if ok else t["bad"])
            self.lbl_answer.config(text=w["fa"] if self.kind == "choice" else w["en"])
            if self.kind in ("listen", "cloze"):
                self.lbl_prompt.config(text=w["fa"])
            if typed:
                self.lbl_example.config(text=w.get("example", ""))
            B("بعدی  (Enter)", self.next_card)

    # --- منطق مرور ---
    def page_practice(self):
        self.heading("تمرین شخصی")
        t = self.t
        panel = self.card(self.main)
        panel.pack(fill="both", expand=True, pady=12)
        tk.Label(panel, text="تمرین برنامهٔ مرور را تغییر نمی‌دهد", bg=t["card"],
                 fg=t["muted"], font=(self.ui_font, 12)).pack(pady=14)

        def select(title, values):
            row = tk.Frame(panel, bg=t["card"])
            row.pack(fill="x", padx=32, pady=8)
            tk.Label(row, text=title, width=14, anchor="e", bg=t["card"],
                     fg=t["fg"], font=(self.ui_font, 11)).pack(side="right")
            box = ttk.Combobox(row, state="readonly", values=values, font=(self.ui_font, 12), justify="right")
            box.current(0)
            box.pack(fill="x", expand=True, ipady=4)
            return box

        mode = select("نوع تمرین", list(MODES.values()))
        source = select("کتاب یا فصل", ["همه"] + self.sources())
        group = select("سطح", ["همه", "سخت یا فراموش‌شده", "جدید", "پیشرفته"])
        duration = select("زمان", ["آزاد", "۳۰ ثانیه", "یک دقیقه", "دو دقیقه"])

        def begin():
            self.start_review(True, list(MODES)[mode.current()],
                              source.get() if source.current() else "",
                              ("all", "weak", "new", "advanced")[group.current()],
                              (0, 30, 60, 120)[duration.current()])

        self.button(panel, "شروع تمرین", begin).pack(pady=18)
        tk.Label(panel, text="جای خالی به جمله‌ای شامل خود لغت نیاز دارد.\nبرای چندگزینه‌ای دو معنی متفاوت لازم است.",
                 bg=t["card"], fg=t["muted"], font=(self.ui_font, 10)).pack()

    def end_session(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
        self.timer = self.deadline = self.current = None
        self.queue = []
        self.stage = "idle"
        self.total = self.session_size = self.session_xp = 0

    def tick(self):
        self.timer = None
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            self.queue.clear()
            self.session_size = self.total
            self.next_card()
            self.clock_label.config(text="پایان زمان")
            return
        self.clock_label.config(text=f"{int(remaining) + 1}s")
        self.timer = self.after(200, self.tick)

    def start_review(self, practice=False, mode=None, source="", group="all", seconds=0, limit=None):
        mode = mode or self.cfg["mode"]
        pool = session(self.words, mode, practice, source, group,
                       self.cfg["limit"] if limit is None else limit)
        if not pool and practice:
            messagebox.showinfo("تمرین", "لغت کافی برای این تمرین وجود ندارد. فیلترها را تغییر بده.")
            return
        self.end_session()
        self.mode = mode
        self.retries.clear()
        self.queue, self.practice = pool, practice
        self.session_size, self.correct = len(pool), 0
        self.finished = False
        self.show("review")
        self.next_card()
        if seconds and self.stage != "idle":
            self.deadline = time.monotonic() + seconds
            self.tick()

    def next_card(self):
        if not self.queue:
            if self.timer is not None:
                self.after_cancel(self.timer)
            self.timer = self.deadline = self.current = None
            self.clock_label.config(text="")
            self.stage = "idle"
            if self.total and not self.finished:
                self.finished = True
                self.on_finish()
            self.render_review()
            if self.finished and self.total and self.correct / self.total >= 0.7:
                self.after(150, self.confetti)
            return
        self.current = self.queue.pop(0)
        self.hints = 0
        if hasattr(self, "entry") and self.entry.winfo_exists():
            self.entry.delete(0, "end")
        self.kind = self.mode
        if self.kind == "smart":
            self.kind = "type" if self.current["level"] >= 2 else "recall"
        self.stage = {"recall": "front", "choice": "choice"}.get(self.kind, "typing")
        if self.kind == "choice":
            self.options = choices(self.current, self.words)
        self.render_review()
        if self.kind == "listen" or (self.kind == "recall" and self.cfg["speak"]):
            self.pronounce(self.current["en"])

    def reveal(self):
        self.stage = "back"
        self.render_review()
        answer = self.lbl_answer
        for delay, size in ((0, 16), (40, 20), (80, 24)):
            self.after(delay, lambda n=size: answer.configure(font=(self.ui_font, n))
                       if answer.winfo_exists() and self.stage == "back" else None)

    def hint(self):
        if self.stage not in ("front", "typing"):
            return
        s = self.current["en"] if self.stage == "typing" else self.current["fa"]
        self.hints = min(self.hints + 1, max(len(s) - 1, 1))
        self.render_review()

    def check(self, _e=None):
        if self.stage != "typing":
            return
        ok = self.entry.get().strip().lower() == self.current["en"].lower()
        self.finish_typed(ok)

    def give_up(self):
        if self.stage == "typing":
            self.finish_typed(False)

    def finish_typed(self, ok):
        if self.stage not in ("typing", "choice"):
            return
        self.last_ok = ok
        self.apply("good" if ok else "again")
        self.stage = "typed"
        self.focus_set()
        self.render_review()
        if self.cfg["speak"]:
            self.pronounce(self.current["en"])

    def grade(self, rating):
        if self.stage != "back":
            return
        self.apply(rating)
        self.next_card()

    def effective_rating(self, rating):
        if rating != "again" and (self.hints or self.current["id"] in self.retries):
            return "hard"
        return rating

    def apply(self, rating):
        w = self.current
        rating = self.effective_rating(rating)
        ok = rating != "again"
        if not self.practice:
            w.update(schedule(w, rating))
            if not ok and w["id"] not in self.retries:
                self.retries.add(w["id"])
                self.queue.insert(3, w)
                self.session_size += 1
        self.total += 1
        self.correct += 1 if ok else 0
        rec = self.log.setdefault(date.today().isoformat(), [0, 0])
        before = rec[1]
        rec[1] += 1
        rec[0] += 1 if ok else 0

        # امتیاز (XP): تایپی بیشتر، با راهنما کمتر، تمرین آزاد نصف
        gain = (15 if self.kind == "type" else 10) if ok else 2
        if ok and self.hints:
            gain = 5
        if self.practice:
            gain = max(1, gain // 2)
        self.last_gain = gain
        self.add_xp(gain, save=False)
        self.sound("ok" if ok else "bad")
        goal = int(self.cfg["goal"])
        if before < goal <= rec[1]:
            self.profile["goal_hits"] = self.profile.get("goal_hits", 0) + 1
            self.toast(f"🎯 هدف امروز ({goal} مرور) کامل شد! آفرین", "good")
        self.check_badges(save=False)
        self.store.record(w, self.kind, rating, self.practice, self.hints, self.log, self.profile)

    def say(self):
        if self.current:
            self.pronounce(self.current["en"])

    def on_key(self, e):
        if self.current_page != "review":
            return
        if e.widget is getattr(self, "entry", None):
            return
        k, st = e.keysym, self.stage
        if st == "front" and k in ("space", "Return"):
            self.reveal()
        elif st == "back" and e.char and e.char in "1234۱۲۳۴":
            self.grade(RATINGS[int(e.char) - 1])
        elif st == "typed" and k in ("space", "Return"):
            self.next_card()
