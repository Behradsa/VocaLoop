"""اجرای خودکار یادآوری با هر بار ورود به سیستم (ویندوز: Registry، لینوکس: ~/.config/autostart)."""
import os
import sys
from pathlib import Path

from vocab_trainer.paths import APP_DIR, FROZEN, IS_WIN

NAME = "VocabTrainer"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
OLD_STARTUP_BAT = (Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows"
                   / "Start Menu" / "Programs" / "Startup" / "vocab-notify.bat")
LINUX_AUTOSTART = (Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
                   / "autostart" / "vocab-trainer.desktop")


def python_runner():
    py = Path(sys.executable)
    if IS_WIN:
        pyw = py.with_name("pythonw.exe")  # بدون پنجره‌ی کنسول
        return pyw if pyw.exists() else py
    return py


def command_parts(extra=()):
    """دستور اجرای برنامه به‌صورت لیست آرگومان."""
    if FROZEN:
        return [sys.executable, *extra]
    return [str(python_runner()), str(APP_DIR / "main.py"), *extra]


def exec_quote(arg):
    """نقل‌قول کردن آرگومان برای فیلد Exec در فایل‌های .desktop لینوکس."""
    arg = str(arg).replace("%", "%%")
    if not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    for ch in ("\\", '"', "`", "$"):
        arg = arg.replace(ch, "\\" + ch)
    return f'"{arg}"'


def _win_command():
    return " ".join(p if p.startswith("--") else f'"{p}"' for p in command_parts(["--notify", "--delay"]))


def _icon_path():
    from vocab_trainer.paths import RESOURCE_DIR
    return RESOURCE_DIR / "vocab_icon.png"


def is_enabled():
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, NAME)
            return True
        except Exception:
            return False
    return LINUX_AUTOSTART.exists()


def enable():
    if IS_WIN:
        import winreg
        OLD_STARTUP_BAT.unlink(missing_ok=True)  # نسخه‌ی قدیمی نصب
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, _win_command())
        return
    exec_line = " ".join(exec_quote(p) for p in command_parts(["--notify", "--delay"]))
    LINUX_AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
    LINUX_AUTOSTART.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Vocab Trainer Reminder\n"
        "Comment=Vocabulary review reminder\n"
        f"Exec={exec_line}\n"
        f"Icon={_icon_path()}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )


def disable():
    if IS_WIN:
        import winreg
        OLD_STARTUP_BAT.unlink(missing_ok=True)
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                                winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, NAME)
        except FileNotFoundError:
            pass
        return
    LINUX_AUTOSTART.unlink(missing_ok=True)
