import csv
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

# از همان توابع و فایل words.json برنامه‌ی قبلی استفاده می‌کنیم
from vocab_trainer import autostart
from vocab_trainer import shortcut
from vocab_trainer.paths import DATA_DIR, IS_WIN, RESOURCE_DIR
from vocab_trainer.vocab import DATA_FILE, INTERVALS, due_words, load_words, save_words

HERE = DATA_DIR
SETTINGS_FILE = HERE / "settings.json"
LOG_FILE = HERE / "review_log.json"
PROFILE_FILE = HERE / "profile.json"
ALIVE_FILE = HERE / ".gui_alive"  # نشانه‌ی باز بودن برنامه برای نوتیف
DEFAULTS = {"theme": "light", "mode": "smart", "limit": 0, "speak": False,
            "goal": 10, "sound": True, "rtl_fix": sys.platform.startswith("linux")}
UI = "Segoe UI" if IS_WIN else "DejaVu Sans"

LIGHT = dict(bg="#f4f6fb", card="#ffffff", fg="#1f2937", muted="#6b7280",
             accent="#4f46e5", accent_fg="#ffffff", good="#16a34a",
             bad="#dc2626", side="#1e1b4b", side_fg="#c7d2fe", border="#e5e7eb")
DARK = dict(bg="#0f172a", card="#1e293b", fg="#f1f5f9", muted="#94a3b8",
            accent="#818cf8", accent_fg="#0f172a", good="#4ade80",
            bad="#f87171", side="#020617", side_fg="#94a3b8", border="#334155")
THEMES = {"light": LIGHT, "dark": DARK}

NAV = [("home", "🏠  خانه"), ("review", "🧠  مرور"), ("add", "➕  افزودن لغت"),
       ("words", "📚  لغت‌ها"), ("stats", "📊  آمار"),
       ("achievements", "🏆  دستاوردها"), ("settings", "⚙️  تنظیمات")]

TITLES = ["تازه‌کار", "کنجکاو", "کوشا", "حرفه‌ای", "استاد", "اسطوره"]

# (شناسه، ایموجی، عنوان، توضیح، شرط)
BADGES = [
    ("first_word", "🌱", "اولین لغت", "اولین لغتت رو اضافه کردی", lambda a: len(a.words) >= 1),
    ("ten_words", "📗", "۱۰ لغت", "۱۰ لغت داری", lambda a: len(a.words) >= 10),
    ("fifty_words", "📚", "۵۰ لغت", "۵۰ لغت داری", lambda a: len(a.words) >= 50),
    ("hundred_words", "🏛️", "۱۰۰ لغت", "۱۰۰ لغت داری", lambda a: len(a.words) >= 100),
    ("first_review", "🎯", "اولین مرور", "اولین کارت رو مرور کردی",
     lambda a: a.total_reviews() >= 1),
    ("reviews_100", "💪", "۱۰۰ مرور", "۱۰۰ بار مرور کردی", lambda a: a.total_reviews() >= 100),
    ("streak_3", "🔥", "۳ روز متوالی", "۳ روز پشت‌سر هم مرور کردی",
     lambda a: a.profile.get("best_streak", 0) >= 3),
    ("streak_7", "⚡", "هفته‌ی طلایی", "۷ روز پشت‌سر هم مرور کردی",
     lambda a: a.profile.get("best_streak", 0) >= 7),
    ("streak_30", "👑", "۳۰ روز متوالی", "یک ماه تمام مرور کردی",
     lambda a: a.profile.get("best_streak", 0) >= 30),
    ("perfect", "💎", "جلسه‌ی بی‌نقص", "یه جلسه‌ی ۵ لغتی رو بدون اشتباه تموم کردی",
     lambda a: a.profile.get("perfect", 0) > 0),
    ("master", "🏆", "لغت تسلط‌یافته", "یه لغت به سطح ۵ رسید",
     lambda a: any(w["level"] >= 5 for w in a.words)),
    ("goal", "🎉", "هدف روزانه", "هدف روزانه‌ات رو کامل کردی",
     lambda a: a.profile.get("goal_hits", 0) > 0),
]

STARTER = [
    ("apple", "سیب", "I eat an apple every day."),
    ("friend", "دوست", "She is my best friend."),
    ("happy", "خوشحال", "I am happy to see you."),
    ("beautiful", "زیبا", "What a beautiful day!"),
    ("journey", "سفر", "Life is a long journey."),
    ("knowledge", "دانش", "Knowledge is power."),
    ("challenge", "چالش", "This is a big challenge for me."),
    ("improve", "بهتر کردن", "I want to improve my English."),
    ("remember", "به خاطر سپردن", "I can't remember his name."),
    ("opportunity", "فرصت", "This is a great opportunity."),
    ("curious", "کنجکاو", "Children are naturally curious."),
    ("achieve", "به دست آوردن", "You can achieve your goals."),
]


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# Tk روی لینوکس ترتیب راست‌به‌چپ را رعایت نمی‌کند. با arabic-reshaper و python-bidi متن‌های
# نمایشی را قبل از رسم «بصری» می‌کنیم. فقط برای نمایش است؛ داده‌ها دست‌نخورده می‌مانند.
try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:
    arabic_reshaper = get_display = None

_ARABIC = re.compile("[\u0600-\u06FF\u0750-\u077F]")
_PRESENTATION = re.compile("[\uFB50-\uFDFF\uFE70-\uFEFF]")
RTL_FIX = bool(load_json(SETTINGS_FILE, {}).get(
    "rtl_fix", DEFAULTS["rtl_fix"])) and arabic_reshaper is not None


def fa(text):
    """متن فارسی را برای نمایش درست روی Tk لینوکس آماده می‌کند."""
    if not RTL_FIX or not isinstance(text, str) or _PRESENTATION.search(text):
        return text
    lines = []
    for line in text.split("\n"):
        if _ARABIC.search(line):
            line = get_display(arabic_reshaper.reshape(line), base_dir="R")
        lines.append(line)
    return "\n".join(lines)


def _install_rtl_patch():
    orig = tk.Misc._options

    def _options(self, cnf, kw=None):
        if isinstance(cnf, dict) and "text" in cnf:
            cnf = dict(cnf, text=fa(cnf["text"]))
        if kw and "text" in kw:
            kw = dict(kw, text=fa(kw["text"]))
        return orig(self, cnf, kw)
    tk.Misc._options = _options

    def wrap(fn):
        def inner(*args, **kw):
            args = tuple(fa(a) if isinstance(a, str) else a for a in args)
            for k in ("title", "message", "prompt"):
                if isinstance(kw.get(k), str):
                    kw[k] = fa(kw[k])
            return fn(*args, **kw)
        return inner
    for name in ("showinfo", "showwarning", "showerror", "askyesno", "askquestion",
                 "askokcancel", "askretrycancel", "askyesnocancel"):
        setattr(messagebox, name, wrap(getattr(messagebox, name)))
    simpledialog.askstring = wrap(simpledialog.askstring)


if RTL_FIX:
    _install_rtl_patch()


def speak(text):
    """تلفظ لغت با موتور صدای خود ویندوز (بدون نصب چیز اضافه)."""
    if sys.platform != "win32":
        for exe in ("espeak-ng", "espeak", "spd-say"):
            path = shutil.which(exe)
            if path:
                def run_linux(path=path):
                    try:
                        subprocess.run([path, text], timeout=30,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    except Exception:
                        pass
                threading.Thread(target=run_linux, daemon=True).start()
                return
        return
    safe = text.replace("'", "''")
    cmd = ["powershell", "-NoProfile", "-Command",
           "Add-Type -AssemblyName System.Speech; "
           f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{safe}')"]

    def run():
        try:
            subprocess.run(cmd, creationflags=0x08000000, timeout=30)
        except Exception:
            pass
    threading.Thread(target=run, daemon=True).start()


class App(tk.Tk):
    def __init__(self):
        super().__init__(className="VocabTrainer")
        self.title("Vocab Trainer")
        if sys.platform == "win32":
            try:  # آیکون صحیح در نوار وظیفه (به‌جای آیکون پایتون)
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    "VocabTrainer.App")
            except Exception:
                pass
        try:
            if IS_WIN:
                self.iconbitmap(str(RESOURCE_DIR / "vocab.ico"))
            else:
                self._icon = tk.PhotoImage(file=str(RESOURCE_DIR / "vocab_icon.png"))
                self.iconphoto(True, self._icon)
        except Exception:
            pass
        self.pick_font()
        self.geometry("920x720")
        self.minsize(780, 560)
        self.words = load_words()
        self.cfg = {**DEFAULTS, **load_json(SETTINGS_FILE, {})}
        self.log = load_json(LOG_FILE, {})
        self.profile = {"name": "", "xp": 0, "badges": {}, "best_streak": 0,
                        "perfect": 0, "goal_hits": 0, **load_json(PROFILE_FILE, {})}
        self.session_xp = self.last_gain = 0
        self.finished = False
        self.toast_queue, self.toast_active = [], False
        self.queue, self.current = [], None
        self.stage, self.kind = "idle", "recall"
        self.correct = self.total = self.session_size = self.hints = 0
        self.practice = False
        self.last_ok = False
        self.last_source = ""
        self.current_page = "home"
        self.build_shell()
        self.bind("<Key>", self.on_key)
        self.heartbeat()
        if due_words(self.words):
            self.start_review()  # آزمون خودکار با هر بار باز شدن
        else:
            self.show("home")
        # پنجره را جلوی بقیه می‌آورد تا از زیر برنامه‌های دیگر پنهان نماند
        self.lift()
        self.attributes("-topmost", True)
        self.after(800, lambda: self.attributes("-topmost", False))
        if not SETTINGS_FILE.exists():
            self.after(900, self.first_run)  # اولین اجرا: پرسیدن درباره‌ی یادآوری خودکار

    def pick_font(self):
        """روی لینوکس بهترین فونت نصب‌شده با پشتیبانی فارسی را انتخاب می‌کند."""
        global UI
        if IS_WIN:
            return
        from tkinter import font
        have = set(font.families(self))
        for name in ("Vazirmatn", "DejaVu Sans", "Noto Sans", "Ubuntu", "Cantarell",
                     "Liberation Sans"):
            if name in have:
                UI = name
                return

    def heartbeat(self):
        try:
            ALIVE_FILE.write_text(str(time.time()))
        except OSError:
            pass
        self.after(2000, self.heartbeat)

    @property
    def t(self):
        return THEMES[self.cfg["theme"]]

    # ---------------- ساختار کلی ----------------
    def setup_style(self):
        t = self.t
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Treeview", background=t["card"], fieldbackground=t["card"],
                    foreground=t["fg"], rowheight=30, borderwidth=0, font=(UI, 11))
        s.configure("Treeview.Heading", background=t["bg"], foreground=t["muted"],
                    font=(UI, 10, "bold"), relief="flat")
        s.map("Treeview", background=[("selected", t["accent"])],
              foreground=[("selected", t["accent_fg"])])
        s.configure("TCombobox", fieldbackground=t["bg"], background=t["border"],
                    foreground=t["fg"], arrowcolor=t["fg"], bordercolor=t["border"])
        self.option_add("*TCombobox*Listbox.background", t["card"])
        self.option_add("*TCombobox*Listbox.foreground", t["fg"])
        self.option_add("*TCombobox*Listbox.font", (UI, 12))
        s.configure("Acc.Horizontal.TProgressbar", troughcolor=t["border"],
                    background=t["accent"], borderwidth=0, thickness=8)

    def build_shell(self):
        for w in self.winfo_children():
            w.destroy()
        t = self.t
        self.configure(bg=t["bg"])
        self.setup_style()
        side = tk.Frame(self, bg=t["side"], width=200)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="📘 Vocab", bg=t["side"], fg="white",
                 font=(UI, 18, "bold")).pack(pady=(26, 22), padx=18, anchor="w")
        self.nav = {}
        for key, label in NAV:
            b = tk.Button(side, text=label, anchor="e", relief="flat", bd=0,
                          font=(UI, 12), bg=t["side"], fg=t["side_fg"],
                          activebackground=t["accent"], activeforeground="white",
                          padx=20, pady=12, cursor="hand2", takefocus=0,
                          command=lambda k=key: self.show(k))
            b.pack(fill="x")
            self.nav[key] = b
        self.main = tk.Frame(self, bg=t["bg"])
        self.main.pack(side="left", fill="both", expand=True, padx=26, pady=22)

    def show(self, page):
        self.current_page = page
        t = self.t
        for c in self.main.winfo_children():
            c.destroy()
        for k, b in self.nav.items():
            on = k == page
            b.config(bg=t["accent"] if on else t["side"],
                     fg="white" if on else t["side_fg"])
        getattr(self, "page_" + page)()
        if page == "review":
            self.render_review()

    # ---------------- ابزارهای ظاهری ----------------
    def card(self, parent):
        t = self.t
        return tk.Frame(parent, bg=t["card"], highlightbackground=t["border"],
                        highlightthickness=1)

    def heading(self, text):
        t = self.t
        tk.Label(self.main, text=text, font=(UI, 22, "bold"), bg=t["bg"],
                 fg=t["fg"], anchor="e").pack(fill="x")

    def button(self, parent, text, cmd, kind="primary"):
        t = self.t
        colors = {"primary": (t["accent"], t["accent_fg"]), "good": (t["good"], "white"),
                  "bad": (t["bad"], "white"), "ghost": (t["border"], t["fg"])}
        bg, fg = colors[kind]
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                         activebackground=bg, activeforeground=fg, relief="flat",
                         bd=0, font=(UI, 12, "bold"), padx=18, pady=9,
                         cursor="hand2", takefocus=0)

    def entry_widget(self, parent, justify="left", size=13, **kw):
        t = self.t
        return tk.Entry(parent, font=(UI, size), justify=justify, bg=t["bg"],
                        fg=t["fg"], insertbackground=t["fg"], relief="flat",
                        highlightthickness=1, highlightbackground=t["border"],
                        highlightcolor=t["accent"], **kw)

    # ---------------- صفحه‌ی مرور ----------------
    def page_review(self):
        t, m = self.t, self.main
        head = tk.Frame(m, bg=t["bg"])
        head.pack(fill="x")
        tk.Label(head, text="مرور لغات", font=(UI, 22, "bold"), bg=t["bg"],
                 fg=t["fg"]).pack(side="right")
        self.lbl_counts = tk.Label(head, bg=t["bg"], fg=t["muted"], font=(UI, 10))
        self.lbl_counts.pack(side="left")
        self.lbl_xp = tk.Label(head, bg=t["bg"], fg=t["accent"], font=(UI, 11, "bold"))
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
        self.lbl_tag = tk.Label(top, bg=t["card"], fg=t["muted"], font=(UI, 11))
        self.lbl_tag.pack(side="right")
        tk.Button(top, text="🔊", command=self.say, relief="flat", bd=0,
                  bg=t["card"], fg=t["fg"], font=(UI, 14), cursor="hand2",
                  takefocus=0, activebackground=t["card"]).pack(side="left")
        self.lbl_prompt = tk.Label(card, bg=t["card"], fg=t["fg"],
                                   font=(UI, 34, "bold"), wraplength=560)
        self.lbl_prompt.pack(pady=(36, 6))
        self.lbl_example = tk.Label(card, bg=t["card"], fg=t["muted"],
                                    font=(UI, 11, "italic"), wraplength=560)
        self.lbl_example.pack()
        self.lbl_answer = tk.Label(card, bg=t["card"], fg=t["accent"],
                                   font=(UI, 24), wraplength=560)
        self.lbl_answer.pack(pady=(14, 4))
        self.lbl_msg = tk.Label(card, bg=t["card"], fg=t["fg"], font=(UI, 14, "bold"))
        self.lbl_msg.pack(pady=4)
        self.entry = self.entry_widget(card, justify="center", size=16, width=26)
        self.entry.bind("<Return>", self.check)
        self.act = tk.Frame(card, bg=t["card"])
        self.act.pack(side="bottom", pady=(10, 26))

    def hint_text(self):
        if not self.hints:
            return ""
        w, n = self.current, self.hints
        if self.kind == "type":
            return w["en"][:n] + "  " + " ".join("_" for _ in w["en"][n:])
        return w["fa"][:n] + " …"

    def render_review(self):
        if self.current_page != "review":
            return
        t, w, st = self.t, self.current, self.stage
        for c in self.act.winfo_children():
            c.destroy()
        self.entry.pack_forget()
        self.lbl_example.config(text="")
        self.lbl_answer.config(text="")
        self.lbl_msg.config(text="")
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

        typed = self.kind == "type"
        tag = "فارسی ← انگلیسی (بنویس)" if typed else "انگلیسی ← فارسی"
        if self.practice:
            tag = "تمرین آزاد  •  " + tag
        self.lbl_tag.config(text=tag)
        if typed:
            self.lbl_prompt.config(text=w["fa"])
        else:
            self.lbl_prompt.config(text=w["en"])
            self.lbl_example.config(text=w.get("example", ""))

        if st == "front":
            self.lbl_answer.config(text=self.hint_text())
            B("نمایش معنی  (Space)", self.reveal)
            B("💡 راهنما", self.hint, "ghost")
        elif st == "back":
            self.lbl_answer.config(text=w["fa"])
            B("❌ بلد نبودم [1]", lambda: self.grade(False), "bad")
            B("✅ بلد بودم [2]", lambda: self.grade(True), "good")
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
                                else f"❌ جواب درست: {w['en']}",
                                fg=t["good"] if ok else t["bad"])
            if typed:
                self.lbl_example.config(text=w.get("example", ""))
            B("بعدی  (Enter)", self.next_card)

    # --- منطق مرور ---
    def start_review(self, practice=False):
        pool = list(self.words) if practice else due_words(self.words)
        random.shuffle(pool)
        if self.cfg["limit"]:
            pool = pool[:self.cfg["limit"]]
        self.queue, self.practice = pool, practice
        self.session_size, self.correct, self.total = len(pool), 0, 0
        self.session_xp, self.finished = 0, False
        self.stage = "idle"
        self.show("review")
        self.next_card()

    def next_card(self):
        if not self.queue:
            self.stage = "idle"
            if self.total and not self.finished:
                self.finished = True
                self.on_finish()
            self.render_review()
            if self.finished and self.total and self.correct / self.total >= 0.7:
                self.after(150, self.confetti)
            return
        self.current = self.queue.pop()
        self.hints = 0
        if hasattr(self, "entry") and self.entry.winfo_exists():
            self.entry.delete(0, "end")
        mode = self.cfg["mode"]
        typed = mode == "type" or (mode == "smart" and self.current["level"] >= 2)
        self.kind = "type" if typed else "recall"
        self.stage = "typing" if typed else "front"
        self.render_review()
        if not typed and self.cfg["speak"]:
            speak(self.current["en"])

    def reveal(self):
        self.stage = "back"
        self.render_review()

    def hint(self):
        if self.stage not in ("front", "typing"):
            return
        s = self.current["en"] if self.kind == "type" else self.current["fa"]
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
        self.last_ok = ok
        self.apply(ok)
        self.stage = "typed"
        self.focus_set()
        self.render_review()
        if self.cfg["speak"]:
            speak(self.current["en"])

    def grade(self, ok):
        self.apply(ok)
        self.next_card()

    def apply(self, ok):
        w = self.current
        self.total += 1
        self.correct += 1 if ok else 0
        rec = self.log.setdefault(date.today().isoformat(), [0, 0])
        before = rec[1]
        rec[1] += 1
        rec[0] += 1 if ok else 0
        save_json(LOG_FILE, self.log)

        # امتیاز (XP): تایپی بیشتر، با راهنما کمتر، تمرین آزاد نصف
        gain = (15 if self.kind == "type" else 10) if ok else 2
        if ok and self.hints:
            gain = 5
        if self.practice:
            gain = max(1, gain // 2)
        self.last_gain = gain
        self.add_xp(gain)
        self.sound("ok" if ok else "bad")
        goal = int(self.cfg["goal"])
        if before < goal <= rec[1]:
            self.profile["goal_hits"] = self.profile.get("goal_hits", 0) + 1
            self.toast(f"🎯 هدف امروز ({goal} مرور) کامل شد! آفرین", "good")
        self.check_badges()
        if self.practice:  # تمرین آزاد برنامه‌ی مرور را عوض نمی‌کند
            return
        if ok:
            if not self.hints:  # با راهنما، سطح بالا نمی‌رود
                w["level"] = min(w["level"] + 1, len(INTERVALS) - 1)
        else:
            w["level"] = 0
        days = INTERVALS[w["level"]]
        w["next_review"] = (date.today() + timedelta(days=days)).isoformat()
        save_words(self.words)

    # ---------------- امتیاز، نشان‌ها، جلوه‌ها ----------------
    def save_profile(self):
        save_json(PROFILE_FILE, self.profile)

    def level_info(self):
        xp = self.profile["xp"]
        lvl = 1
        while xp >= 50 * lvl * lvl:
            lvl += 1
        base, nxt = 50 * (lvl - 1) ** 2, 50 * lvl * lvl
        title = TITLES[min(lvl - 1, len(TITLES) - 1)]
        return lvl, title, (xp - base) / (nxt - base), nxt - xp

    def add_xp(self, n):
        old = self.level_info()[0]
        self.profile["xp"] += n
        self.session_xp += n
        new, title, _f, _l = self.level_info()
        if new > old:
            self.toast(f"⭐ سطح {new}: {title}! ارتقا پیدا کردی", "good")
            self.sound("badge")
        self.save_profile()

    def total_reviews(self):
        return sum(v[1] for v in self.log.values())

    def check_badges(self):
        self.profile["best_streak"] = max(self.profile.get("best_streak", 0),
                                          self.streak())
        new = []
        for bid, emoji, title, _d, cond in BADGES:
            if bid not in self.profile["badges"] and cond(self):
                self.profile["badges"][bid] = date.today().isoformat()
                new.append(f"{emoji} {title}")
        for n in new:
            self.toast("🏆 نشان جدید: " + n)
        if new:
            self.sound("badge")
        self.save_profile()

    def on_finish(self):
        if not self.practice and self.total >= 5:
            self.add_xp(10)  # پاداش تکمیل جلسه
            if self.correct == self.total:
                self.profile["perfect"] = self.profile.get("perfect", 0) + 1
        self.sound("done")
        self.check_badges()

    def session_title(self, pct):
        if pct >= 90:
            return "🎉 عالی بود!"
        if pct >= 60:
            return "👏 کارت خوب بود"
        return "💪 ادامه بده، داری یاد می‌گیری"

    def toast(self, text, kind="accent"):
        self.toast_queue.append((text, kind))
        if not self.toast_active:
            self._next_toast()

    def _next_toast(self):
        if not self.toast_queue:
            self.toast_active = False
            return
        self.toast_active = True
        text, kind = self.toast_queue.pop(0)
        t = self.t
        lbl = tk.Label(self, text=text, bg=t["good"] if kind == "good" else t["accent"],
                       fg="white" if kind == "good" else t["accent_fg"],
                       font=(UI, 12, "bold"), padx=20, pady=10)
        lbl.place(relx=0.5, rely=0.97, anchor="s")
        lbl.lift()

        def done():
            try:
                lbl.destroy()
            except tk.TclError:
                pass
            self._next_toast()
        self.after(2800, done)

    def sound(self, kind):
        if not self.cfg.get("sound"):
            return
        if sys.platform != "win32":
            self.linux_sound(kind)
            return
        seqs = {"ok": [(880, 80)], "bad": [(300, 160)],
                "done": [(660, 100), (880, 100), (1100, 180)],
                "badge": [(784, 100), (1046, 220)]}

        def run():
            try:
                import winsound
                for freq, ms in seqs[kind]:
                    winsound.Beep(freq, ms)
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    def linux_sound(self, kind):
        names = {"ok": "message", "bad": "dialog-warning", "done": "complete",
                 "badge": "service-login"}
        name = names[kind]
        path = Path(f"/usr/share/sounds/freedesktop/stereo/{name}.oga")
        if shutil.which("paplay") and path.exists():
            cmd = ["paplay", str(path)]
        elif shutil.which("canberra-gtk-play"):
            cmd = ["canberra-gtk-play", "-i", name]
        else:
            return

        def run():
            try:
                subprocess.run(cmd, timeout=10, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    def confetti(self):
        cv = getattr(self, "cv", None)
        try:
            if self.current_page != "review" or cv is None or not cv.winfo_exists():
                return
            w, h = cv.winfo_width(), cv.winfo_height()
        except tk.TclError:
            return
        if w < 50:
            return
        t = self.t
        colors = [t["accent"], t["good"], "#fbbf24", "#f472b6", "#38bdf8"]
        parts = []
        for _ in range(70):
            x, y, sz = random.randint(0, w), random.randint(-h // 2, 0), random.randint(6, 11)
            item = cv.create_rectangle(x, y, x + sz, y + sz,
                                       fill=random.choice(colors), outline="")
            parts.append((item, random.uniform(-1.5, 1.5), random.uniform(3, 7)))

        def step(n=0):
            try:
                if n > 75:
                    cv.delete("all")
                    return
                for item, dx, dy in parts:
                    cv.move(item, dx, dy)
                self.after(30, lambda: step(n + 1))
            except tk.TclError:
                pass
        step()

    def say(self):
        if self.current:
            speak(self.current["en"])

    def on_key(self, e):
        if self.current_page != "review":
            return
        if e.widget is getattr(self, "entry", None):
            return
        k, st = e.keysym, self.stage
        if st == "front" and k in ("space", "Return"):
            self.reveal()
        elif st == "back" and e.char in ("1", "۱"):
            self.grade(False)
        elif st == "back" and e.char in ("2", "۲"):
            self.grade(True)
        elif st == "typed" and k in ("space", "Return"):
            self.next_card()

    # ---------------- خانه ----------------
    def greeting(self):
        h = datetime.now().hour
        if 5 <= h < 12:
            return "صبح بخیر ☀️"
        if 12 <= h < 17:
            return "ظهر بخیر 🌤"
        if 17 <= h < 21:
            return "عصر بخیر 🌇"
        return "شب بخیر 🌙"

    def motivation(self, due, streak):
        if not self.words:
            return "اولین قدم: چند لغت اضافه کن و مسیر یادگیری رو شروع کن ✨"
        if streak >= 3:
            return f"🔥 {streak} روز پشت‌سر هم! زنجیره‌ات رو نگه دار"
        if due:
            return f"{due} لغت منتظر توئه؛ چند دقیقه کافیه"
        return "امروز همه‌چیز مرور شده. آفرین! 🎉"

    def add_starter(self):
        n = sum(1 for en, fa, ex in STARTER if self.add_entry(en, fa, ex, "Starter") == "ok")
        save_words(self.words)
        self.check_badges()
        self.toast(f"✨ {n} لغت نمونه اضافه شد", "good")
        self.show("home")

    def page_home(self):
        t, m = self.t, self.main
        due = len(due_words(self.words))
        streak = self.streak()
        name = self.profile.get("name", "")
        tk.Label(m, text=self.greeting() + (f"، {name}" if name else ""),
                 font=(UI, 24, "bold"), bg=t["bg"], fg=t["fg"], anchor="e").pack(fill="x")
        tk.Label(m, text=self.motivation(due, streak), font=(UI, 12), bg=t["bg"],
                 fg=t["muted"], anchor="e").pack(fill="x", pady=(2, 12))

        if not self.words:  # حالت خالی: خوش‌آمدگویی
            c = self.card(m)
            c.pack(fill="x", pady=10, ipady=20)
            tk.Label(c, text="📘", font=(UI, 54), bg=t["card"]).pack(pady=(10, 0))
            tk.Label(c, text="خوش اومدی! بیا اولین لغت‌هات رو اضافه کنیم",
                     font=(UI, 16, "bold"), bg=t["card"], fg=t["fg"]).pack(pady=8)
            row = tk.Frame(c, bg=t["card"])
            row.pack(pady=10)
            self.button(row, "➕ افزودن لغت", lambda: self.show("add")).pack(
                side="left", padx=6)
            self.button(row, f"✨ افزودن {len(STARTER)} لغت نمونه", self.add_starter,
                        "ghost").pack(side="left", padx=6)
            return

        lvl, title, frac, left = self.level_info()
        chips = tk.Frame(m, bg=t["bg"])
        chips.pack(fill="x")

        def chip(big, small, bar=None):
            c = self.card(chips)
            c.pack(side="right", expand=True, fill="both", padx=4)
            tk.Label(c, text=big, font=(UI, 20, "bold"), bg=t["card"],
                     fg=t["accent"]).pack(pady=(10, 0))
            tk.Label(c, text=small, font=(UI, 10), bg=t["card"],
                     fg=t["muted"]).pack(pady=(0, 4 if bar else 10))
            if bar is not None:
                pb = ttk.Progressbar(c, style="Acc.Horizontal.TProgressbar",
                                     maximum=100, value=bar * 100)
                pb.pack(fill="x", padx=16, pady=(0, 12))

        chip(f"🔥 {streak}", "روز متوالی")
        chip(f"⭐ سطح {lvl}", f"{title}  •  {left} XP تا سطح بعد", frac)
        chip(f"📚 {len(self.words)}", "لغت ثبت‌شده")

        row = tk.Frame(m, bg=t["bg"])
        row.pack(fill="x", pady=10)
        goal = int(self.cfg["goal"])
        today = self.log.get(date.today().isoformat(), [0, 0])[1]
        ring = self.card(row)
        ring.pack(side="right", padx=(0, 4))
        size, pad = 160, 14
        cv = tk.Canvas(ring, width=size, height=size, bg=t["card"], highlightthickness=0)
        cv.pack(padx=24, pady=14)
        done = today >= goal
        col = t["good"] if done else t["accent"]
        cv.create_oval(pad, pad, size - pad, size - pad, outline=t["border"], width=12)
        if done:
            cv.create_oval(pad, pad, size - pad, size - pad, outline=col, width=12)
        elif today:
            cv.create_arc(pad, pad, size - pad, size - pad, start=90,
                          extent=-360 * today / goal, style="arc", outline=col, width=12)
        cv.create_text(size / 2, size / 2 - 8, text=f"{min(today, goal)}/{goal}",
                       font=(UI, 24, "bold"), fill=t["fg"])
        cv.create_text(size / 2, size / 2 + 22, text="هدف امروز ✓" if done else "هدف امروز",
                       font=(UI, 10), fill=t["muted"])

        act = self.card(row)
        act.pack(side="right", fill="both", expand=True, padx=(0, 8))
        tk.Label(act, text=f"{due} لغت منتظر مروره" if due else "🎉 همه‌چیز مرور شده",
                 font=(UI, 17, "bold"), bg=t["card"], fg=t["fg"]).pack(pady=(26, 14))
        if due:
            self.button(act, "▶  شروع مرور", self.start_review).pack(ipadx=14, ipady=4)
        else:
            self.button(act, "تمرین آزاد", lambda: self.start_review(practice=True)).pack(
                ipadx=14, ipady=4)
        self.button(act, "➕ افزودن لغت", lambda: self.show("add"), "ghost").pack(pady=(10, 0))

        # لغت امروز
        w = sorted(self.words, key=lambda x: x["en"].lower())[
            date.today().toordinal() % len(self.words)]
        wc = self.card(m)
        wc.pack(fill="x", pady=4)
        tk.Button(wc, text="🔊", command=lambda: speak(w["en"]), relief="flat", bd=0,
                  bg=t["card"], fg=t["fg"], font=(UI, 16), cursor="hand2",
                  takefocus=0, activebackground=t["card"]).pack(side="left", padx=14)
        box = tk.Frame(wc, bg=t["card"])
        box.pack(side="right", padx=18, pady=10)
        tk.Label(box, text="✨ لغت امروز", font=(UI, 9), bg=t["card"], fg=t["muted"],
                 anchor="e").pack(fill="x")
        tk.Label(box, text=f"{w['en']}   =   {w['fa']}", font=(UI, 17, "bold"),
                 bg=t["card"], fg=t["fg"], anchor="e").pack(fill="x")
        if w.get("example"):
            tk.Label(box, text=w["example"], font=(UI, 10, "italic"), bg=t["card"],
                     fg=t["muted"], anchor="e").pack(fill="x")

        # نشان‌ها
        got = self.profile["badges"]
        bc = self.card(m)
        bc.pack(fill="x", pady=8)
        self.button(bc, "همه‌ی نشان‌ها", lambda: self.show("achievements"), "ghost").pack(
            side="left", padx=14, pady=10)
        emojis = " ".join(e for b, e, *_ in BADGES if b in got) or "هنوز نشانی نگرفتی"
        tk.Label(bc, text=f"🏆 {len(got)} از {len(BADGES)}   {emojis}", font=(UI, 12),
                 bg=t["card"], fg=t["fg"]).pack(side="right", padx=18)

    # ---------------- دستاوردها ----------------
    def page_achievements(self):
        t, m = self.t, self.main
        self.heading("دستاوردها")
        lvl, title, frac, left = self.level_info()
        got = self.profile["badges"]
        tk.Label(m, text=f"⭐ سطح {lvl} ({title})  •  {self.profile['xp']} XP   |   "
                         f"🏆 {len(got)} از {len(BADGES)} نشان",
                 font=(UI, 11), bg=t["bg"], fg=t["muted"], anchor="e").pack(fill="x", pady=(2, 8))
        grid = tk.Frame(m, bg=t["bg"])
        grid.pack(fill="both", expand=True)
        for c in range(3):
            grid.columnconfigure(c, weight=1, uniform="b")
        for i, (bid, emoji, name, desc, _f) in enumerate(BADGES):
            on = bid in got
            c = self.card(grid)
            c.grid(row=i // 3, column=2 - i % 3, sticky="nsew", padx=5, pady=5)
            tk.Label(c, text=emoji if on else "🔒", font=(UI, 26), bg=t["card"],
                     fg=t["fg"] if on else t["muted"]).pack(pady=(10, 0))
            tk.Label(c, text=name, font=(UI, 11, "bold"), bg=t["card"],
                     fg=t["fg"] if on else t["muted"]).pack()
            tk.Label(c, text=desc, font=(UI, 9), bg=t["card"], fg=t["muted"],
                     wraplength=170, justify="center").pack(padx=8)
            tk.Label(c, text=got.get(bid, ""), font=(UI, 9), bg=t["card"],
                     fg=t["good"]).pack(pady=(2, 8))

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
        self.words.append({"en": en, "fa": fa, "example": example, "source": source,
                           "added": today, "level": 0, "next_review": today})
        return "ok"

    def page_add(self):
        t, m = self.t, self.main
        self.heading("افزودن لغت")
        self.status = tk.Label(m, text="", bg=t["bg"], fg=t["good"], font=(UI, 11))
        self.status.pack(side="bottom", pady=4)
        cols = tk.Frame(m, bg=t["bg"])
        cols.pack(fill="both", expand=True, pady=12)
        left, right = self.card(cols), self.card(cols)
        left.pack(side="right", fill="both", expand=True, padx=(8, 0))
        right.pack(side="left", fill="both", expand=True, padx=(0, 8))

        def field(label, justify="left"):
            tk.Label(left, text=label, bg=t["card"], fg=t["muted"], font=(UI, 10),
                     anchor="e").pack(fill="x", padx=18, pady=(12, 0))
            e = self.entry_widget(left, justify=justify)
            e.pack(fill="x", padx=18, ipady=5)
            return e

        tk.Label(left, text="رفرنس (از لیست انتخاب کن یا اسم جدید بنویس)",
                 bg=t["card"], fg=t["muted"], font=(UI, 10),
                 anchor="e").pack(fill="x", padx=18, pady=(12, 0))
        self.f_src = ttk.Combobox(left, values=self.sources(), font=(UI, 13))
        self.f_src.pack(fill="x", padx=18, ipady=4)
        self.f_src.set(self.last_source)
        self.f_src.bind("<<ComboboxSelected>>", lambda _e: self.update_src_info())
        self.f_src.bind("<KeyRelease>", lambda _e: self.update_src_info())
        self.src_info = tk.Label(left, text="", bg=t["card"], fg=t["accent"],
                                 font=(UI, 10), anchor="e")
        self.src_info.pack(fill="x", padx=18, pady=(4, 0))
        self.f_en = field("لغت انگلیسی")
        self.f_fa = field("معنی فارسی", "right")
        if RTL_FIX:  # Entry جهت راست‌به‌چپ را رعایت نمی‌کند؛ پیش‌نمایش درست را نشان می‌دهیم
            self.fa_preview = tk.Label(left, text="", bg=t["card"], fg=t["accent"],
                                       font=(UI, 12), anchor="e")
            self.fa_preview.pack(fill="x", padx=18)
            self.f_fa.bind("<KeyRelease>",
                           lambda _e: self.fa_preview.config(text=self.f_fa.get()))
        self.f_ex = field("جمله‌ی نمونه (اختیاری)")
        self.f_src.bind("<Return>", lambda _e: self.f_en.focus_set())
        for e in (self.f_en, self.f_fa, self.f_ex):
            e.bind("<Return>", lambda _e: self.add_one())
        self.button(left, "افزودن", self.add_one).pack(pady=18)
        self.update_src_info()
        self.f_en.focus_set()

        tk.Label(right, text="ثبت دسته‌ای  (هر خط:  word = معنی | جمله)",
                 bg=t["card"], fg=t["muted"], font=(UI, 10),
                 anchor="e").pack(fill="x", padx=18, pady=(12, 4))
        self.bulk = tk.Text(right, height=10, font=(UI, 12), bg=t["bg"], fg=t["fg"],
                            insertbackground=t["fg"], relief="flat",
                            highlightthickness=1, highlightbackground=t["border"],
                            highlightcolor=t["accent"], wrap="word")
        self.bulk.pack(fill="both", expand=True, padx=18)
        row = tk.Frame(right, bg=t["card"])
        row.pack(pady=14)
        self.button(row, "ثبت همه", self.bulk_add).pack(side="left", padx=5)
        self.button(row, "📂 از CSV", self.import_csv, "ghost").pack(side="left", padx=5)

    def say_status(self, text, ok=True):
        self.status.config(text=text, fg=self.t["good"] if ok else self.t["bad"])

    def add_one(self):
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
            save_words(self.words)
            self.refresh_src()
            self.check_badges()
            self.say_status(f"✅ اضافه شد: {self.f_en.get().strip()}")
            for e in (self.f_en, self.f_fa, self.f_ex):
                e.delete(0, "end")
            if RTL_FIX:
                self.fa_preview.config(text="")
            self.f_en.focus_set()

    def tally(self, results):
        added, dups, bad = (results.count(x) for x in ("ok", "dup", "bad"))
        if added:
            save_words(self.words)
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
            self.tree.heading(c, text=fa(heads[c]), command=lambda c=c: self.sort_by(c))
            self.tree.column(c, width=widths[c],
                             anchor="center" if c in ("level", "next") else "w")
        sb = ttk.Scrollbar(wrap, command=self.tree.yview)
        self.tree.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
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
                w["en"], fa(w["fa"]), fa(w.get("source", "")), w["level"],
                w["next_review"]))

    def selected(self):
        return [int(i) for i in self.tree.selection()]

    def delete_selected(self):
        idx = self.selected()
        if idx and messagebox.askyesno("حذف", f"{len(idx)} لغت حذف بشه؟"):
            for i in sorted(idx, reverse=True):
                del self.words[i]
            save_words(self.words)
            self.fill_tree()

    def reset_selected(self):
        for i in self.selected():
            self.words[i]["level"] = 0
            self.words[i]["next_review"] = date.today().isoformat()
        save_words(self.words)
        self.fill_tree()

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
            for k, e in ents.items():
                w[k] = e.get().strip()
            save_words(self.words)
            d.destroy()
            self.fill_tree()
        self.button(d, "ذخیره", save).pack(pady=18)

    # ---------------- آمار ----------------
    def streak(self):
        d, n = date.today(), 0
        if self.log.get(d.isoformat(), [0, 0])[1] == 0:
            d -= timedelta(days=1)
        while self.log.get(d.isoformat(), [0, 0])[1] > 0:
            n += 1
            d -= timedelta(days=1)
        return n

    def bar_chart(self, title, data):
        t = self.t
        c = self.card(self.main)
        c.pack(fill="x", pady=6)
        tk.Label(c, text=title, bg=t["card"], fg=t["muted"], font=(UI, 10),
                 anchor="e").pack(fill="x", padx=16, pady=(10, 0))
        cv = tk.Canvas(c, height=140, bg=t["card"], highlightthickness=0)
        cv.pack(fill="x", padx=10, pady=(0, 8))

        def draw(width):
            cv.delete("all")
            mx = max((v for _, v in data), default=0) or 1
            bw = (width - 40) / len(data)
            for i, (lab, v) in enumerate(data):
                x0, x1 = 20 + i * bw + bw * 0.2, 20 + (i + 1) * bw - bw * 0.2
                y1 = 108
                y0 = y1 - (v / mx) * 80
                cv.create_rectangle(x0, y0, x1, y1, fill=t["accent"], outline="")
                cv.create_text((x0 + x1) / 2, y0 - 9, text=str(v), fill=t["fg"],
                               font=(UI, 9))
                cv.create_text((x0 + x1) / 2, y1 + 14, text=lab, fill=t["muted"],
                               font=(UI, 9))
        cv.bind("<Configure>", lambda e: draw(e.width))

    def page_stats(self):
        t, m = self.t, self.main
        self.heading("آمار")
        tc, tt = self.log.get(date.today().isoformat(), [0, 0])
        cards = [("کل لغات", len(self.words)),
                 ("سررسید امروز", len(due_words(self.words))),
                 ("تسلط‌یافته", sum(1 for w in self.words if w["level"] >= 5)),
                 ("دقت امروز", f"{round(100 * tc / tt)}%" if tt else "—"),
                 ("روز متوالی", self.streak())]
        row = tk.Frame(m, bg=t["bg"])
        row.pack(fill="x", pady=12)
        for label, val in cards:
            c = self.card(row)
            c.pack(side="right", expand=True, fill="x", padx=4)
            tk.Label(c, text=str(val), font=(UI, 22, "bold"), bg=t["card"],
                     fg=t["accent"]).pack(pady=(12, 0))
            tk.Label(c, text=label, font=(UI, 10), bg=t["card"],
                     fg=t["muted"]).pack(pady=(0, 12))
        self.bar_chart("تعداد لغات در هر سطح",
                       [(str(i), sum(1 for w in self.words if w["level"] == i))
                        for i in range(len(INTERVALS))])
        days = [date.today() - timedelta(days=i) for i in range(6, -1, -1)]
        self.bar_chart("مرورهای ۷ روز اخیر",
                       [(d.strftime("%m-%d"), self.log.get(d.isoformat(), [0, 0])[1])
                        for d in days])

    # ---------------- تنظیمات ----------------
    def set_cfg(self, key, val):
        if key in ("limit", "goal"):
            val = int(val)
        self.cfg[key] = val
        save_json(SETTINGS_FILE, self.cfg)
        if key == "theme":
            self.after(10, lambda: (self.build_shell(), self.show(self.current_page)))

    def page_settings(self):
        t, m = self.t, self.main
        self.heading("تنظیمات")
        cols = tk.Frame(m, bg=t["bg"])
        cols.pack(fill="both", expand=True, pady=12)
        left, right = self.card(cols), self.card(cols)
        cols.columnconfigure((0, 1), weight=1, uniform="col")
        cols.rowconfigure(0, weight=1)
        left.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        def section(c, text):
            tk.Label(c, text=text, font=(UI, 12, "bold"), bg=t["card"], fg=t["fg"],
                     anchor="e").pack(fill="x", padx=20, pady=(14, 4))

        def radios(c, key, options, horizontal=False):
            var = tk.StringVar(value=str(self.cfg[key]))
            row = tk.Frame(c, bg=t["card"])
            row.pack(fill="x", padx=30)
            for val, label in options:
                tk.Radiobutton(row, text=label, value=val, variable=var,
                               command=lambda: self.set_cfg(key, var.get()),
                               bg=t["card"], fg=t["fg"], selectcolor=t["card"],
                               activebackground=t["card"], activeforeground=t["fg"],
                               font=(UI, 11), anchor="e", justify="right",
                               wraplength=0 if (horizontal or RTL_FIX) else 270).pack(
                    side="right" if horizontal else "top",
                    fill=None if horizontal else "x", padx=8)

        def check(c, text, key):
            var = tk.BooleanVar(value=bool(self.cfg[key]))
            tk.Checkbutton(c, text=text, variable=var,
                           command=lambda: self.set_cfg(key, var.get()),
                           bg=t["card"], fg=t["fg"], selectcolor=t["card"],
                           activebackground=t["card"], activeforeground=t["fg"],
                           font=(UI, 11), anchor="e", justify="right",
                           wraplength=0 if RTL_FIX else 270).pack(fill="x", padx=30)

        # --- ستون اول: یادگیری ---
        section(left, "🎨 پوسته")
        radios(left, "theme", [("light", "روشن"), ("dark", "تیره")], True)
        section(left, "🧠 نوع آزمون")
        radios(left, "mode", [("smart", "هوشمند (تازه‌ها یادآوری، بقیه تایپی)"),
                              ("recall", "همیشه یادآوری (انگلیسی ← فارسی)"),
                              ("type", "همیشه تایپی (فارسی ← انگلیسی)")])
        section(left, "🔢 حداکثر لغت در هر مرور")
        radios(left, "limit", [("0", "همه"), ("10", "۱۰"), ("20", "۲۰"), ("50", "۵۰")], True)
        section(left, "🎯 هدف روزانه (تعداد مرور)")
        radios(left, "goal", [("5", "۵"), ("10", "۱۰"), ("20", "۲۰"), ("30", "۳۰")], True)

        # --- ستون دوم: شخصی‌سازی و سیستم ---
        section(right, "👤 اسم تو")
        ne = self.entry_widget(right, justify="right")
        ne.pack(fill="x", padx=20, ipady=5)
        ne.insert(0, self.profile.get("name", ""))

        def save_name(_e=None):
            try:
                self.profile["name"] = ne.get().strip()
                self.save_profile()
            except tk.TclError:
                pass
        ne.bind("<Return>", save_name)
        ne.bind("<FocusOut>", save_name)
        section(right, "🔊 صدا")
        check(right, "جلوه‌های صوتی", "sound")
        check(right, "تلفظ خودکار لغت", "speak")
        if not IS_WIN:
            section(right, "🌐 نمایش فارسی")
            check(right, "اصلاح جهت متن (نیاز به راه‌اندازی مجدد)", "rtl_fix")
        section(right, "🚀 اجرا و میانبر")
        av = tk.BooleanVar(value=autostart.is_enabled())
        tk.Checkbutton(right, text="نوتیف با ورود به سیستم", variable=av,
                       command=lambda: self.toggle_autostart(av.get()),
                       bg=t["card"], fg=t["fg"], selectcolor=t["card"],
                       activebackground=t["card"], activeforeground=t["fg"],
                       font=(UI, 11), anchor="e", justify="right",
                       wraplength=0 if RTL_FIX else 270).pack(fill="x", padx=30)
        self.button(right, "🔔 تست نوتیف", self.test_notification, "ghost").pack(pady=(8, 0))
        self.button(right, "🖥 ساخت میانبر", self.make_shortcut,
                    "ghost").pack(pady=(8, 0))
        section(right, "💾 داده‌ها")
        row = tk.Frame(right, bg=t["card"])
        row.pack(pady=(0, 16))
        self.button(row, "پشتیبان‌گیری", self.backup, "ghost").pack(side="left", padx=5)
        self.button(row, "📂 پوشه", self.open_folder, "ghost").pack(
            side="left", padx=5)

    def test_notification(self):
        from vocab_trainer import notifier
        err = notifier.send_test()
        if err:
            messagebox.showerror("تست نوتیف",
                                 f"ارسال نوتیف خطا داد:\n{err}\n\nجزئیات: {notifier.LOG_FILE}")
        else:
            messagebox.showinfo(
                "تست نوتیف",
                "نوتیف ارسال شد. اگه چیزی ندیدی، حالت Do Not Disturb (Focus Assist) "
                "سیستم رو چک کن و اگه روشنه، خاموشش کن.")

    def make_shortcut(self):
        try:
            shortcut.create()
            messagebox.showinfo("میانبر", "میانبر روی دسکتاپ و منوی Start ساخته شد ✅")
        except Exception as e:
            messagebox.showerror("خطا", f"ساخت میانبر ممکن نشد:\n{e}")

    def toggle_autostart(self, on):
        try:
            autostart.enable() if on else autostart.disable()
        except Exception as e:
            messagebox.showerror("خطا", f"تغییر اجرای خودکار ممکن نشد:\n{e}")

    def first_run(self):
        from tkinter import simpledialog
        try:
            # اول علامت «اولین اجرا انجام شد» ذخیره می‌شود تا سؤال‌ها دوباره تکرار نشوند
            save_json(SETTINGS_FILE, self.cfg)
        except OSError as e:
            messagebox.showerror(
                "خطا", f"ذخیره‌ی اطلاعات توی این پوشه ممکن نیست:\n{e}\n\n"
                       "پوشه‌ی برنامه رو به یه مسیر معمولی (مثل C:\\vocab) ببر.")
            return
        name = simpledialog.askstring("خوش اومدی 👋", "اسمت چیه؟ (اختیاری)", parent=self)
        if name and name.strip():
            self.profile["name"] = name.strip()
            self.save_profile()
            self.show(self.current_page)
        if messagebox.askyesno(
                "یادآوری خودکار",
                "می‌خوای با هر بار روشن شدن ویندوز، یادآوری مرور لغت‌ها نمایش داده بشه؟\n"
                "(بعداً از بخش تنظیمات قابل تغییره)"):
            self.toggle_autostart(True)
        if messagebox.askyesno(
                "میانبر", "یه میانبر روی دسکتاپ و منوی Start ساخته بشه؟\n"
                "(برای اجرای راحت‌تر برنامه)"):
            self.make_shortcut()
        save_json(SETTINGS_FILE, self.cfg)

    def backup(self):
        save_words(self.words)
        dst = HERE / f"words_backup_{date.today().isoformat()}.json"
        shutil.copy(DATA_FILE, dst)
        messagebox.showinfo("پشتیبان", f"ذخیره شد:\n{dst.name}")

    def open_folder(self):
        try:
            if IS_WIN:
                os.startfile(HERE)
            else:
                subprocess.Popen(["xdg-open", str(HERE)])
        except Exception:
            pass


if __name__ == "__main__":
    App().mainloop()
