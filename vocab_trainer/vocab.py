import json
import random
from datetime import date, timedelta
from pathlib import Path

from vocab_trainer.paths import DATA_DIR

DATA_FILE = DATA_DIR / "words.json"
INTERVALS = [1, 2, 4, 8, 16, 32, 64]  # فاصله مرور (روز) برای هر سطح


# ---------- ذخیره و بارگذاری ----------
def load_words():
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return []


def save_words(words):
    DATA_FILE.write_text(
        json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def due_words(words):
    today = date.today().isoformat()
    return [w for w in words if w["next_review"] <= today]


# ---------- افزودن سریع هنگام مطالعه ----------
def quick_add(words):
    source = input("نام رفرنس (مثلاً اسم کتاب/مقاله): ").strip()
    print("فرمت: word = معنی | جمله‌ی نمونه (اختیاری)")
    print("برای پایان، یک خط خالی بزن.\n")
    existing = {w["en"].lower() for w in words}
    added = 0
    while True:
        line = input("+ ").strip()
        if not line:
            break
        if "=" not in line:
            print("  فرمت اشتباهه، دوباره بزن (word = معنی)")
            continue
        en, rest = line.split("=", 1)
        fa, _, example = rest.partition("|")
        en, fa, example = en.strip(), fa.strip(), example.strip()
        if not en or not fa:
            print("  لغت یا معنی خالیه")
            continue
        if en.lower() in existing:
            print("  این لغت قبلاً ثبت شده، رد شد.")
            continue
        words.append({
            "en": en,
            "fa": fa,
            "example": example,
            "source": source,
            "added": date.today().isoformat(),
            "level": 0,
            "next_review": date.today().isoformat(),  # امروز اولین مرور
        })
        existing.add(en.lower())
        added += 1
        save_words(words)  # بعد از هر لغت ذخیره می‌شه
    print(f"\n{added} لغت اضافه شد ✅")


# ---------- آزمون ----------
def review(words):
    due = due_words(words)
    if not due:
        print("امروز لغتی برای مرور نداری 🎉")
        return
    random.shuffle(due)
    print(f"\n📚 {len(due)} لغت برای مرور (هر وقت خواستی q بزن تا خارج بشی)\n")
    correct = 0
    done = 0
    for w in due:
        if w["level"] < 2:
            # مرحله‌ی یادگیری: انگلیسی ← یادآوری معنی
            print(f"━━ {w['en']}")
            if w.get("example"):
                print(f"   «{w['example']}»")
            if input("   (Enter برای دیدن معنی) ").strip().lower() == "q":
                break
            print(f"   معنی: {w['fa']}")
            ok = input("   بلد بودی؟ (y/n): ").strip().lower() == "y"
        else:
            # مرحله‌ی تثبیت: فارسی ← نوشتن لغت انگلیسی
            print(f"━━ {w['fa']}")
            ans = input("   انگلیسی؟ ").strip()
            if ans.lower() == "q":
                break
            ok = ans.lower() == w["en"].lower()
            print("   ✅ درسته" if ok else f"   ❌ جواب: {w['en']}")
        done += 1
        if ok:
            correct += 1
            w["level"] = min(w["level"] + 1, len(INTERVALS) - 1)
        else:
            w["level"] = 0
        days = INTERVALS[w["level"]]
        w["next_review"] = (date.today() + timedelta(days=days)).isoformat()
        save_words(words)
    if done:
        print(f"\nنتیجه: {correct} از {done} 👏")


# ---------- برنامه‌ی اصلی ----------
def main():
    words = load_words()
    print("=== Vocab Trainer ===")

    # هر بار که برنامه باز می‌شه، آزمون لغات سررسید خودکار شروع می‌شه
    if due_words(words):
        review(words)

    while True:
        print(f"\nکل لغات: {len(words)} | سررسید: {len(due_words(words))}")
        print("1) افزودن لغت از مطالعه   2) مرور   3) خروج")
        choice = input("> ").strip()
        if choice == "1":
            quick_add(words)
        elif choice == "2":
            review(words)
        elif choice == "3":
            break


if __name__ == "__main__":
    main()
