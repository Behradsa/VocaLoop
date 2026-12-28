"""نقطه‌ی ورود برنامه (برای اجرای عادی و برای ساخت exe / باینری لینوکس).

  main.py                 ← باز کردن برنامه
  main.py --notify        ← چک لغت‌های سررسید و نوتیف (با --delay کمی صبر می‌کند)
  main.py --notify-test   ← فرستادن یک نوتیف آزمایشی
  main.py --install       ← فعال‌کردن یادآوری با هر بار ورود به سیستم
  main.py --uninstall     ← غیرفعال‌کردن آن
  main.py --shortcut      ← ساخت میانبر (منوی برنامه‌ها / دسکتاپ)
  main.py --remove-shortcut ← حذف میانبرهای لینوکس
"""
import sys


def run():
    args = sys.argv[1:]
    if "--notify" in args:
        from vocab_trainer import notifier
        notifier.run(delay="--delay" in args)
    elif "--notify-test" in args:
        from vocab_trainer import notifier
        err = notifier.send_test()
        print(err or "OK")
    elif "--install" in args:
        from vocab_trainer import autostart
        autostart.enable()
    elif "--uninstall" in args:
        from vocab_trainer import autostart
        autostart.disable()
    elif "--shortcut" in args:
        from vocab_trainer import shortcut
        shortcut.create()
    elif "--remove-shortcut" in args:
        from vocab_trainer import shortcut
        shortcut.remove()
    else:
        from vocab_trainer.server import run_server
        run_server(args)


if __name__ == "__main__":
    run()
