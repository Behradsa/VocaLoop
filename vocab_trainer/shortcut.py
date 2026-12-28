"""ساخت میانبر برای اجرای راحت برنامه (ویندوز: دسکتاپ + Start، لینوکس: منوی برنامه‌ها + دسکتاپ)."""
import os
import subprocess
import sys
from pathlib import Path

from vocab_trainer.autostart import command_parts, exec_quote, python_runner
from vocab_trainer.paths import APP_DIR, FROZEN, IS_WIN, RESOURCE_DIR


def _q(text):
    return str(text).replace("'", "''")  # فرار از آپوستروف در PowerShell


def _create_windows():
    if FROZEN:
        target, args = sys.executable, ""
        icon = f"{sys.executable},0"  # آیکون داخل خود exe
    else:
        target, args = str(python_runner()), f'"{APP_DIR / "main.py"}"'
        icon = str(RESOURCE_DIR / "vocab.ico")

    ps = (
        "$w = New-Object -ComObject WScript.Shell\n"
        "foreach ($f in 'Desktop','Programs') {\n"
        "  $dir = [Environment]::GetFolderPath($f)\n"
        "  $s = $w.CreateShortcut((Join-Path $dir 'Vocab Trainer.lnk'))\n"
        f"  $s.TargetPath = '{_q(target)}'\n"
        f"  $s.Arguments = '{_q(args)}'\n"
        f"  $s.WorkingDirectory = '{_q(APP_DIR)}'\n"
        f"  $s.IconLocation = '{_q(icon)}'\n"
        "  $s.Description = 'Vocab Trainer'\n"
        "  $s.Save()\n"
        "}\n"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                   creationflags=0x08000000, check=True, timeout=30)


def _desktop_dir():
    try:
        out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True,
                             text=True, timeout=5).stdout.strip()
        if out and Path(out).is_dir():
            return Path(out)
    except Exception:
        pass
    d = Path.home() / "Desktop"
    return d if d.is_dir() else None


def _create_linux():
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    apps = data_home / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    exec_line = " ".join(exec_quote(p) for p in command_parts())
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Vocab Trainer\n"
        "Name[fa]=آموزش لغت\n"
        "Comment=Learn English vocabulary with spaced repetition\n"
        f"Exec={exec_line}\n"
        f"Icon={RESOURCE_DIR / 'vocab_icon.png'}\n"
        "Terminal=false\n"
        "Categories=Education;Languages;\n"
        "StartupWMClass=VocabTrainer\n"
    )
    targets = [apps / "vocab-trainer.desktop"]
    desk = _desktop_dir()
    if desk:
        targets.append(desk / "Vocab Trainer.desktop")
    for f in targets:
        f.write_text(content, encoding="utf-8")
        f.chmod(0o755)
        try:  # در GNOME بدون این، میانبر دسکتاپ «غیرقابل اعتماد» است
            subprocess.run(["gio", "set", str(f), "metadata::trusted", "true"],
                           capture_output=True, timeout=5)
        except Exception:
            pass


def create():
    if IS_WIN:
        _create_windows()
    elif sys.platform.startswith("linux"):
        _create_linux()
    else:
        raise RuntimeError("ساخت میانبر روی این سیستم‌عامل پشتیبانی نمی‌شود")


def remove():
    """حذف میانبرهای لینوکس (برای uninstall)."""
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    (data_home / "applications" / "vocab-trainer.desktop").unlink(missing_ok=True)
    desk = _desktop_dir()
    if desk:
        (desk / "Vocab Trainer.desktop").unlink(missing_ok=True)
