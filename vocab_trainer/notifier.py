import os
import subprocess
import sys
import time
import traceback
from datetime import datetime

from vocab_trainer.autostart import command_parts
from vocab_trainer.paths import APP_DIR, DATA_DIR, FROZEN, IS_WIN, RESOURCE_DIR
from .learning import due_words
from .storage import Store

LOG_FILE = DATA_DIR / "notify.log"  # اگه نوتیف نیومد، علتش اینجا نوشته می‌شه
ALIVE_FILE = DATA_DIR / ".web_alive"  # برنامه‌ی گرافیکی هر چند ثانیه این فایل را به‌روز می‌کند

# ---------- تنظیمات ----------
START_DELAY = 5          # ثانیه صبر بعد از لاگین، قبل از اولین نوتیف
RETRY_GAP = 10           # فاصله‌ی بین نوتیف‌ها (ثانیه)
MAX_NOTIFICATIONS = 3    # تعداد نوتیف‌ها اگه کاربر آزمون رو باز نکرد
FORCE_OPEN = True        # بعد از نوتیف آخر، آزمون خودکار باز بشه


def log(msg):
    try:
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 100_000:
            LOG_FILE.write_text("", encoding="utf-8")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n")
    except OSError:
        pass


def fix_std_streams():
    """برنامه‌ی بدون کنسول (exe / pythonw) stdin/stdout ندارد و subprocess روی ویندوز
    با خطای «handle is invalid» می‌شکند؛ اینجا جایگزین بی‌خطر می‌گذاریم."""
    for name, mode in (("stdin", "r"), ("stdout", "w"), ("stderr", "w")):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, mode))


def web_command():
    return command_parts(["--review"])


def web_is_open():
    """اگه پنجره‌ی آزمون باز باشه، فایل نشانه تازه به‌روز شده."""
    try:
        return time.time() - ALIVE_FILE.stat().st_mtime < 30
    except OSError:
        return False


def open_web():
    subprocess.Popen(web_command(), cwd=str(APP_DIR),
                     start_new_session=not IS_WIN)


def wait_for_web(seconds):
    """تا seconds ثانیه منتظر می‌ماند؛ اگه پنجره باز شد زودتر True برمی‌گرداند."""
    end = time.time() + seconds
    while time.time() < end:
        if web_is_open():
            return True
        time.sleep(0.5)
    return web_is_open()


def messages(count, attempt):
    titles = {1: "وقت مرور لغات ⏰", 2: "یادآوری دوم ⏰", 3: "آخرین یادآوری ⚠️"}
    if attempt == 1:
        msg = f"{count} لغت منتظر مروره"
    elif attempt < MAX_NOTIFICATIONS or not FORCE_OPEN:
        msg = f"{count} لغت هنوز مرور نشده. همین الان شروع کن!"
    else:
        msg = f"{count} لغت هنوز مرور نشده. آزمون چند ثانیه‌ی دیگه خودکار باز می‌شه"
    return titles.get(attempt, titles[3]), msg


# ---------------- ویندوز ----------------
def launch_target():
    """چیزی که دکمه‌ی «شروع آزمون» توی نوتیف ویندوز اجرا می‌کنه."""
    if FROZEN:
        return sys.executable
    bat = DATA_DIR / "start_quiz.bat"
    cmd = " ".join(f'"{p}"' for p in web_command())
    bat.write_text(f'@echo off\nstart "" {cmd}\n', encoding="utf-8")
    return str(bat)


def notify_windows(count, attempt, wait=True):
    from winotify import Notification, audio

    title, msg = messages(count, attempt)
    icon = RESOURCE_DIR / "vocab_icon.png"
    toast = Notification(app_id="Vocab Trainer", title=title, msg=msg,
                         duration="long", icon=str(icon) if icon.exists() else "")
    try:
        toast.set_audio(audio.Default if attempt == 1 else audio.Reminder, loop=False)
    except Exception:
        pass
    toast.add_actions(label="شروع آزمون", launch=launch_target())
    toast.show()
    return wait_for_web(RETRY_GAP) if wait else False


# ---------------- لینوکس ----------------
def notify_linux(count, attempt):
    title, msg = messages(count, attempt)
    icon = RESOURCE_DIR / "vocab_icon.png"
    base = ["notify-send", "-a", "Vocab Trainer"]
    if icon.exists():
        base += ["-i", str(icon)]
    if attempt >= MAX_NOTIFICATIONS and FORCE_OPEN:
        base += ["-u", "critical"]
    with_action = base + ["-A", "start=شروع آزمون", "--wait", title, msg]
    try:
        proc = subprocess.Popen(with_action, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True)
    except FileNotFoundError:  # notify-send نصب نیست
        return wait_for_web(RETRY_GAP)

    time.sleep(0.4)
    if proc.poll() not in (None, 0):  # نسخه‌ی قدیمی libnotify که -A ندارد
        subprocess.run(base + [title, msg], stderr=subprocess.DEVNULL)
        return wait_for_web(RETRY_GAP)

    deadline = time.time() + RETRY_GAP
    while time.time() < deadline:
        if proc.poll() is not None:
            if proc.stdout.read().strip() == "start":  # کاربر دکمه را زد
                open_web()
                return True
            return wait_for_web(max(0.0, deadline - time.time()))  # نوتیف بسته شد
        if web_is_open():
            proc.terminate()
            return True
        time.sleep(0.5)
    proc.terminate()
    return False


def notify(count, attempt):
    if not IS_WIN:
        return notify_linux(count, attempt)
    return notify_windows(count, attempt)


def send_test():
    """نوتیف آزمایشی (برای دکمه‌ی «تست نوتیف»). None یعنی خطایی نبود، وگرنه متن خطا."""
    fix_std_streams()
    try:
        if IS_WIN:
            notify_windows(3, 1, wait=False)
        else:
            subprocess.run(["notify-send", "-a", "Vocab Trainer", "Vocab Trainer",
                            "Test notification"], check=True, timeout=10)
        log("تست نوتیف: ارسال شد")
        return None
    except Exception:
        err = traceback.format_exc()
        log("تست نوتیف خطا داد:\n" + err)
        return err.strip().splitlines()[-1]


def run(delay=False):
    fix_std_streams()
    log(f"شروع (delay={delay})")
    if delay:
        time.sleep(START_DELAY)  # صبر کوتاه تا دسکتاپ بالا بیاد

    if web_is_open():
        return
    count = len(due_words(Store().words()))
    log(f"لغت‌های سررسید: {count}، برنامه باز است: {web_is_open()}")
    if not count or web_is_open():  # لغتی برای مرور نیست یا برنامه از قبل بازه
        return

    for attempt in range(1, MAX_NOTIFICATIONS + 1):
        try:
            opened = notify(count, attempt)
        except Exception:
            log("خطا در نوتیف:\n" + traceback.format_exc())
            opened = wait_for_web(RETRY_GAP)
        log(f"نوتیف {attempt}: کاربر آزمون را باز کرد = {opened}")
        if opened:  # کاربر آزمون را باز کرد؛ دیگر مزاحم نشو
            return

    if FORCE_OPEN:
        log("باز کردن خودکار آزمون")
        open_web()


if __name__ == "__main__":
    run("--delay" in sys.argv)
