import os
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import autostart, dictionary, shortcut
from .paths import DATA_DIR, IS_WIN, RESOURCE_DIR
from .learning import INTERVALS, due_words, forecast
from .review_ui import ReviewPages
from .library_ui import LibraryPages
from .storage import Store

HERE = DATA_DIR
ALIVE_FILE = HERE / ".gui_alive"  # نشانه‌ی باز بودن برنامه برای نوتیف
DEFAULTS = {"theme": "light", "mode": "smart", "limit": 0, "speak": False,
            "goal": 10, "sound": True, "rtl_fix": sys.platform.startswith("linux")}
UI = "Segoe UI" if IS_WIN else "DejaVu Sans"

LIGHT = dict(bg="#f1f5f9", card="#ffffff", fg="#1f2937", muted="#6b7280",
             accent="#0f766e", accent_fg="#ffffff", good="#16a34a",
             bad="#dc2626", side="#102b37", side_fg="#c1dfdf", border="#e5e7eb")
DARK = dict(bg="#0f172a", card="#1e293b", fg="#f1f5f9", muted="#94a3b8",
            accent="#5eead4", accent_fg="#0f172a", good="#4ade80",
            bad="#f87171", side="#020617", side_fg="#94a3b8", border="#334155")
THEMES = {"light": LIGHT, "dark": DARK}

NAV = [("home", "🏠  خانه"), ("review", "🧠  مرور"), ("practice", "🎯  تمرین"), ("add", "➕  افزودن لغت"),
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

STARTER = [(key, data[0], data[1]) for key, data in dictionary.STARTER_DATA.items()]


# Tk روی لینوکس ترتیب راست‌به‌چپ را رعایت نمی‌کند. با arabic-reshaper و python-bidi متن‌های
# نمایشی را قبل از رسم «بصری» می‌کنیم. فقط برای نمایش است؛ داده‌ها دست‌نخورده می‌مانند.
try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:
    arabic_reshaper = get_display = None

_ARABIC = re.compile("[\u0600-\u06FF\u0750-\u077F]")
_PRESENTATION = re.compile("[\uFB50-\uFDFF\uFE70-\uFEFF]")
RTL_FIX = False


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


_patched = False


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
    cmd = ["powershell", "-NoProfile", "-Command",
           "Add-Type -AssemblyName System.Speech; "
           "(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak($env:VOCAB_SPEECH)"]

    def run():
        try:
            subprocess.run(cmd, creationflags=0x08000000, timeout=30,
                           env={**os.environ, "VOCAB_SPEECH": text})
        except Exception:
            pass
    threading.Thread(target=run, daemon=True).start()


class App(ReviewPages, LibraryPages, tk.Tk):
    format_fa = staticmethod(fa)

    def pronounce(self, text):
        speak(text)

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
        self.ui_font = UI
        self.geometry(f"{min(1040, self.winfo_screenwidth())}x{min(760, self.winfo_screenheight() - 80)}")
        self.minsize(780, 560)
        global RTL_FIX, _patched
        try:
            self.store = Store()
        except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error) as exc:
            self.withdraw()
            messagebox.showerror("خطای بارگذاری", f"خواندن اطلاعات ممکن نشد. فایل‌های قبلی تغییری نکرده‌اند.\n{HERE}\n{exc}",
                                 parent=self)
            self.destroy()
            raise
        try:
            self.store.backup(daily=True)
        except (OSError, sqlite3.Error) as exc:
            messagebox.showwarning("خطای پشتیبان‌گیری", str(exc), parent=self)
        self.words = self.store.words()
        settings = self.store.get("settings")
        self.cfg = {**DEFAULTS, **(settings or {})}
        RTL_FIX = bool(self.cfg["rtl_fix"] and arabic_reshaper)
        self.rtl_fix = RTL_FIX
        if RTL_FIX and not _patched:
            _install_rtl_patch()
            _patched = True
        self.log = self.store.get("review_log", {})
        self.profile = {"name": "", "xp": 0, "badges": {}, "best_streak": 0,
                        "perfect": 0, "goal_hits": 0, **self.store.get("profile", {})}
        self.timer = None
        self.deadline = None
        self.retries = set()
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
        if settings is None:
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
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="📘 Vocab", bg=t["side"], fg="white",
                 font=(UI, 18, "bold")).pack(pady=(26, 22), padx=18, anchor="w")
        self.nav = {}
        for key, label in NAV:
            b = tk.Button(side, text=label, anchor="e", relief="flat", bd=0,
                          font=(UI, 12), bg=t["side"], fg=t["side_fg"],
                          activebackground=t["accent"], activeforeground="white",
                          padx=16, pady=9, cursor="hand2", takefocus=0,
                          command=lambda k=key: self.show(k))
            b.pack(fill="x")
            self.nav[key] = b
        self.viewport = tk.Frame(self, bg=t["bg"])
        self.viewport.pack(fill="both", expand=True, padx=18, pady=16)
        self.bind("<MouseWheel>", self.scroll_page)

    def scroll_page(self, event):
        if self.canvas and event.widget.winfo_toplevel() == self and not isinstance(
                event.widget, (tk.Text, ttk.Combobox)):
            if self.main.winfo_reqheight() > self.canvas.winfo_height():
                self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def show(self, page):
        if self.deadline and page != "review":
            self.end_session()
        self.current_page = page
        t = self.t
        for c in self.viewport.winfo_children():
            c.destroy()
        self.canvas = None
        if page in ("review", "words"):
            self.main = tk.Frame(self.viewport, bg=t["bg"])
            self.main.pack(fill="both", expand=True)
        else:
            cv = self.canvas = tk.Canvas(self.viewport, bg=t["bg"], highlightthickness=0)
            scrollbar = ttk.Scrollbar(self.viewport, command=cv.yview)
            scrollbar.pack(side="right", fill="y")
            cv.configure(yscrollcommand=scrollbar.set)
            cv.pack(fill="both", expand=True)
            self.main = tk.Frame(cv, bg=t["bg"])
            window = cv.create_window(0, 0, window=self.main, anchor="nw")

            def resize(event):
                height = self.main.winfo_reqheight()
                cv.itemconfigure(window, width=cv.winfo_width())
                cv.configure(scrollregion=(0, 0, cv.winfo_width(), height))

            cv.bind("<Configure>", resize)
            self.main.bind("<Configure>", resize)
        for k, b in self.nav.items():
            on = k == page
            b.config(bg=t["accent"] if on else t["side"],
                     fg=t["accent_fg"] if on else t["side_fg"])
        getattr(self, "page_" + page)()
        if page == "review":
            self.render_review()

    # ---------------- ابزارهای ظاهری ----------------
    def pair_panels(self, container, first, second):
        container.columnconfigure((0, 1), weight=1, uniform="columns")
        container.rowconfigure(0, weight=1)
        stacked = None

        def arrange(event):
            nonlocal stacked
            if stacked == (event.width < 720):
                return
            stacked = event.width < 720
            first.grid(row=0, column=0 if stacked else 1, columnspan=2 if stacked else 1,
                       sticky="nsew", padx=4, pady=4)
            second.grid(row=int(stacked), column=0, columnspan=2 if stacked else 1,
                        sticky="nsew", padx=4, pady=4)

        first.grid(row=0, column=1, sticky="nsew")
        second.grid(row=0, column=0, sticky="nsew")
        container.bind("<Configure>", arrange)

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

    # ---------------- امتیاز، نشان‌ها، جلوه‌ها ----------------
    def save_profile(self):
        self.store.put("profile", self.profile)

    def level_info(self):
        xp = self.profile["xp"]
        lvl = 1
        while xp >= 50 * lvl * lvl:
            lvl += 1
        base, nxt = 50 * (lvl - 1) ** 2, 50 * lvl * lvl
        title = TITLES[min(lvl - 1, len(TITLES) - 1)]
        return lvl, title, (xp - base) / (nxt - base), nxt - xp

    def add_xp(self, n, save=True):
        old = self.level_info()[0]
        self.profile["xp"] += n
        self.session_xp += n
        new, title, _f, _l = self.level_info()
        if new > old:
            self.toast(f"⭐ سطح {new}: {title}! ارتقا پیدا کردی", "good")
            self.sound("badge")
        if save:
            self.save_profile()

    def total_reviews(self):
        return sum(v[1] for v in self.log.values())

    def check_badges(self, save=True):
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
        if save:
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
        self.store.add_new(self.words)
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
        remaining = max(0, goal - today)
        count = min(due, remaining or due, self.cfg["limit"] or due)
        plan = f"برنامه امروز • {count} از {due} لغت آماده" if due else "مرور امروز کامل شد ✓"
        tk.Label(act, text=plan, font=(UI, 15, "bold"), bg=t["card"], fg=t["fg"]).pack(pady=(18, 8))
        if due:
            self.button(act, "شروع مرور روزانه",
                        lambda: self.start_review(limit=count)).pack(ipadx=14)
        else:
            self.button(act, "تمرین شخصی", lambda: self.show("practice")).pack(ipadx=14)
        weak = sum(bool(w.get("lapses") or w.get("difficulty", 5) >= 6) for w in self.words)
        if weak:
            self.button(act, f"تمرین {weak} لغت سخت",
                        lambda: self.start_review(True, group="weak"), "ghost").pack(pady=8)
        else:
            self.button(act, "افزودن لغت", lambda: self.show("add"), "ghost").pack(pady=8)
        self.bar_chart("برنامهٔ هفت روز آینده • امروز شامل مرورهای عقب‌افتاده است", forecast(self.words))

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

    def heatmap(self):
        t = self.t
        panel = self.card(self.main)
        panel.pack(fill="x", pady=6)
        title = "فعالیت ۲۶ هفتهٔ اخیر • رنگ پررنگ‌تر یعنی مرور بیشتر"
        caption = tk.Label(panel, text=title, bg=t["card"], fg=t["muted"], font=(UI, 11))
        caption.pack(anchor="e", padx=14, pady=6)
        cv = tk.Canvas(panel, bg=t["card"], highlightthickness=0, height=126)
        cv.pack(fill="x", padx=12, pady=6)
        today = date.today()
        start = today - timedelta(days=25 * 7 + (today.weekday() + 2) % 7)
        colors = [t["border"], "#99d5c9", "#44bba6", "#178978", "#075c54"]

        def draw(event):
            cv.delete("all")
            cell = min(event.width / 26, 18)
            for i in range((today - start).days + 1):
                day = (start + timedelta(days=i)).isoformat()
                n = self.log.get(day, [0, 0])[1]
                x, y = event.width - (i // 7 + 1) * cell, i % 7 * cell
                color = colors[sum(n >= k for k in (1, 5, 10, 20))]
                block = cv.create_rectangle(x, y, x + cell - 3, y + cell - 3, fill=color, outline="")
                cv.tag_bind(block, "<Enter>", lambda e, d=day, v=n: caption.config(text=f"{d}  •  {v} مرور"))
        cv.bind("<Configure>", draw)
        cv.bind("<Leave>", lambda e: caption.config(text=title))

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
        self.heatmap()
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
        self.store.put("settings", self.cfg)
        if key == "theme":
            self.after(10, lambda: (self.build_shell(), self.show(self.current_page)))

    def page_settings(self):
        t, m = self.t, self.main
        self.heading("تنظیمات")
        cols = tk.Frame(m, bg=t["bg"])
        cols.pack(fill="both", expand=True, pady=12)
        left, right = self.card(cols), self.card(cols)
        self.pair_panels(cols, left, right)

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
        self.button(row, "ذخیره", self.backup, "ghost").pack(side="left", padx=2)
        self.button(row, "بازیابی", self.restore, "ghost").pack(side="left", padx=2)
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
            self.store.put("settings", self.cfg)
        except (OSError, sqlite3.Error) as e:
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
        self.store.put("settings", self.cfg)

    def backup(self):
        try:
            dst = self.store.backup()
            messagebox.showinfo("پشتیبان", str(dst))
        except (OSError, sqlite3.Error) as exc:
            messagebox.showerror("خطا", str(exc))

    def restore(self):
        path = filedialog.askopenfilename(initialdir=self.store.backups,
                                          filetypes=[("Vocab Trainer", "*.sqlite3")])
        if not path or not messagebox.askyesno("بازیابی", "اطلاعات فعلی پشتیبان‌گیری و جایگزین شود؟"):
            return
        try:
            self.store.restore(path)
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError) as exc:
            messagebox.showerror("خطای بازیابی", str(exc))
            return
        messagebox.showinfo("بازیابی", "بازیابی انجام شد. دوباره برنامه را باز کنید.")
        self.destroy()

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
