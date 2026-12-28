"""Scheduling and quiz construction independent of the desktop interface."""
import random
import re
from datetime import date, timedelta

INTERVALS = (1, 2, 4, 8, 16, 32, 64)  # initial estimates for legacy cards
RATINGS = ("again", "hard", "good", "easy")
MODES = {"smart": "هوشمند", "recall": "کارت", "type": "نوشتن",
         "choice": "چندگزینه‌ای", "listen": "دیکته", "cloze": "جای خالی"}


def due_words(words, today=None):
    key = (today or date.today()).isoformat()
    return [w for w in words if w["next_review"] <= key]


def schedule(word, rating, today=None):
    """Estimate an interval from the last one and a bounded difficulty score (1–10)."""
    today = today or date.today()
    difficulty = word.get("difficulty", 5)
    previous = word.get("interval", INTERVALS[word["level"]])
    difficulty = min(10, max(1, difficulty + dict(again=2, hard=1, good=0, easy=-1)[rating]))
    if rating == "again":
        days, level = 1, 0
    else:
        factor = {"hard": 1.15, "good": 2.5 - difficulty / 10,
                  "easy": 3.5 - difficulty / 10}[rating]
        days = min(365, round(previous * factor))
        level = min(6, word["level"] + {"hard": 0, "good": 1, "easy": 2}[rating])
    return dict(level=level, interval=days, difficulty=difficulty,
                lapses=word.get("lapses", 0) + int(rating == "again"),
                last_review=today.isoformat(), next_review=(today + timedelta(days=days)).isoformat())


def forecast(words, today=None):
    today = today or date.today()
    counts = [0] * 7
    for word in words:
        offset = max(0, (date.fromisoformat(word["next_review"]) - today).days)
        if offset < 7:
            counts[offset] += 1
    return [((today + timedelta(days=i)).strftime("%m-%d"), n) for i, n in enumerate(counts)]


def blank(word):
    pattern = r"(?<!\w)" + re.escape(word["en"]) + r"(?!\w)"
    result, count = re.subn(pattern, "____", word.get("example") or "", flags=re.I)
    return result if count else ""


def choices(word, words):
    other = sorted({w["fa"] for w in words} - {word["fa"]})
    options = random.sample(other, min(3, len(other))) + [word["fa"]]
    random.shuffle(options)
    return options


def session(words, mode, practice=False, source="", group="all", limit=0):
    pool = list(words) if practice else due_words(words)
    if source:
        pool = [w for w in pool if w.get("source") == source]
    if group == "weak":
        pool = [w for w in pool if w.get("lapses", 0) or w.get("difficulty", 5) >= 6]
    elif group == "new":
        pool = [w for w in pool if not w.get("last_review") and not w["level"]]
    elif group == "advanced":
        pool = [w for w in pool if w["level"] >= 4]
    if mode == "cloze":
        pool = [w for w in pool if blank(w)]
    if mode == "choice" and len({w["fa"] for w in words}) < 2:
        return []
    random.shuffle(pool)
    if not practice:
        pool.sort(key=lambda w: (w["next_review"], -w.get("difficulty", 5)))
    return pool[:limit or None]

