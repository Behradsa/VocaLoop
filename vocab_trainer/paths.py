"""مسیرها: کنار هم‌بودن کد با داده، یا پوشه‌ی داده‌ی کاربر (AppData در ویندوز، ~/.local/share در لینوکس)."""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # True وقتی برنامه با PyInstaller بسته‌بندی شده
IS_WIN = sys.platform == "win32"


def _default_data_dir():
    if IS_WIN:
        return Path(os.environ.get("APPDATA", str(Path.home()))) / "VocabTrainer"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "VocabTrainer"


def _writable(folder):
    """آیا می‌شود در این پوشه فایل ساخت؟ (داخل Program Files معمولاً نمی‌شود)"""
    try:
        probe = Path(folder) / ".write_test"
        probe.write_text("x")
        probe.unlink()
        return True
    except OSError:
        return False


if FROZEN:
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent.parent

if os.environ.get("VOCAB_DATA_DIR"):  # برای تست یا نصب سفارشی
    DATA_DIR = Path(os.environ["VOCAB_DATA_DIR"])
elif FROZEN or not IS_WIN:
    # لغت‌ها و تنظیمات جدا از پوشه‌ی برنامه می‌مانند، پس با آپدیت یا جابه‌جایی برنامه نمی‌پرند
    DATA_DIR = _default_data_dir()
else:
    DATA_DIR = APP_DIR  # ویندوز + اجرا از سورس: کنار خود برنامه (مثل قبل)
    if not _writable(APP_DIR):
        # پوشه‌ی برنامه قابل نوشتن نیست (مثلاً داخل Program Files)؛ داده‌ها در AppData ذخیره می‌شوند
        DATA_DIR = _default_data_dir()

# فایل‌های همراه برنامه (مثل آیکون) در حالت exe/باینری داخل پوشه‌ی _internal هستند
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR)) / "assets"

DATA_DIR.mkdir(parents=True, exist_ok=True)
