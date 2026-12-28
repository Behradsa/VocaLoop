from datetime import date

from .learning import due_words, schedule, session
from .storage import Store


def quick_add(words, store):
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
        store.add_new(words)  # بعد از هر لغت ذخیره می‌شه
    print(f"\n{added} لغت اضافه شد ✅")


# ---------- آزمون ----------
def review(words, store):
    due = session(words, "smart")
    if not due:
        print("امروز لغتی برای مرور نداری 🎉")
        return
    log = store.get("review_log", {})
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
        correct += int(ok)
        rating = "good" if ok else "again"
        w.update(schedule(w, rating))
        counts = log.setdefault(date.today().isoformat(), [0, 0])
        counts[0] += int(ok)
        counts[1] += 1
        store.record(w, "cli", rating, False, 0, log)
    if done:
        print(f"\nنتیجه: {correct} از {done} 👏")


# ---------- برنامه‌ی اصلی ----------
def main():
    store = Store()
    store.backup(daily=True)
    words = store.words()
    print("=== Vocab Trainer ===")

    # هر بار که برنامه باز می‌شه، آزمون لغات سررسید خودکار شروع می‌شه
    if due_words(words):
        review(words, store)

    while True:
        print(f"\nکل لغات: {len(words)} | سررسید: {len(due_words(words))}")
        print("1) افزودن لغت از مطالعه   2) مرور   3) خروج")
        choice = input("> ").strip()
        if choice == "1":
            quick_add(words, store)
        elif choice == "2":
            review(words, store)
        elif choice == "3":
            break


if __name__ == "__main__":
    main()
