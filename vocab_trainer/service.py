"""Operations shared by browser tabs. The server serializes database changes."""
import csv
import io
from datetime import date, timedelta

from . import autostart, dictionary
from .learning import MODES, RATINGS, blank, choices, forecast, schedule, session

DEFAULTS = dict(theme="light", mode="smart", limit=0, speak=False, goal=10, sound=True)
FIELDS = ("en", "source", *dictionary.FIELDS)


def streak(log):
    day = date.today()
    if not log.get(day.isoformat(), [0, 0])[1]:
        day -= timedelta(days=1)
    count = 0
    while log.get(day.isoformat(), [0, 0])[1]:
        count += 1
        day -= timedelta(days=1)
    return count


def award(profile, words, log):
    reviews = sum(n for _, n in log.values())
    best = profile["best_streak"] = max(profile["best_streak"], streak(log))
    earned = dict(first_word=words, ten_words=len(words) >= 10, fifty_words=len(words) >= 50,
                  hundred_words=len(words) >= 100, first_review=reviews, reviews_100=reviews >= 100,
                  streak_3=best >= 3, streak_7=best >= 7, streak_30=best >= 30,
                  perfect=profile["perfect"], goal=profile["goal_hits"],
                  master=any(w["level"] >= 5 for w in words))
    for key, eligible in earned.items():
        if eligible:
            profile["badges"].setdefault(key, date.today().isoformat())


def card(word, mode, pool):
    if mode == "smart":
        mode = "type" if word["level"] >= 2 else "recall"
    result = dict(word=word, mode=mode,
                  intervals={r: schedule(word, r)["interval"] for r in RATINGS})
    if mode == "cloze":
        result["prompt"] = blank(word)
    if mode == "choice":
        result["options"] = choices(word, pool)
    return result


class Trainer:
    def __init__(self, store):
        self.store = store

    def profile(self):
        return {**dict(name="", xp=0, badges={}, best_streak=0, perfect=0, goal_hits=0),
                **self.store.get("profile", {})}

    def settings(self):
        return {**DEFAULTS, **self.store.get("settings", {})}

    def state(self):
        words = self.store.words()
        log = self.store.get("review_log", {})
        return dict(words=words, log=log, profile=self.profile(), settings=self.settings(),
                    today=date.today().isoformat(), forecast=forecast(words), streak=streak(log),
                    modes=MODES, fields=dictionary.FIELDS, startup=autostart.is_enabled(),
                    folder=str(self.store.folder))

    def configure(self, name, theme, mode, goal, limit, sound=False, speak=False):
        if (mode not in MODES or theme not in ("light", "dark") or
                not 1 <= int(goal) <= 10000 or not 0 <= int(limit) <= 10000):
            raise ValueError
        with self.store.transaction() as db:
            self.store._put(db, "settings", dict(mode=mode, theme=theme, goal=int(goal),
                            limit=int(limit), sound=bool(sound), speak=bool(speak)))
            self.store._put(db, "profile", dict(self.profile(), name=name.strip()))

    def save(self, entries, edit=None):
        words = self.store.words()
        seen = {w["en"].casefold() for w in words if w["id"] != edit}
        sources = {w["source"].casefold(): w["source"] for w in words if w.get("source")}
        today = date.today().isoformat()
        pending = []
        duplicates = invalid = 0
        for row in entries:
            values = {k: row[k].strip() for k in FIELDS if k in row}
            key = values.get("en", "").casefold()
            if not key or not values.get("fa"):
                invalid += 1
                continue
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            source = values.get("source", "")
            values["source"] = sources.setdefault(source.casefold(), source)
            extras = dict(zip(dictionary.FIELDS, dictionary.STARTER_DATA.get(key, ())))
            pending.append(dict(extras, **values))
        if edit:
            target = next((w for w in words if w["id"] == edit), None)
            if not target or len(entries) != 1:
                raise ValueError
            if pending:
                target.update(pending[0])
                self.store.update([target])
        elif pending:
            for word in pending:
                word.update(added=today, level=0, next_review=today)
            self.store.add_new(pending)
            profile = self.profile()
            award(profile, words + pending, self.store.get("review_log", {}))
            self.store.put("profile", profile)
        return dict(saved=len(pending), duplicates=duplicates, invalid=invalid)

    def starter(self):
        return self.save([dict(en=k, fa=v[0], example=v[1], source="Starter")
                          for k, v in dictionary.STARTER_DATA.items()])

    def import_csv(self, content, source):
        entries = []
        for i, row in enumerate(csv.reader(io.StringIO(content.lstrip("\ufeff")))):
            en, fa, example, ref = (row + [""] * 4)[:4]
            if not i and en.strip().lower() in ("en", "word", "english"):
                continue
            entries.append(dict(en=en, fa=fa, example=example, source=ref.strip() or source))
        return self.save(entries)

    def change(self, ids, action):
        selected = set(ids)
        words = [w for w in self.store.words() if w["id"] in selected]
        if action == "delete":
            self.store.delete(words)
        elif action == "reset":
            for w in words:
                for key in ("interval", "difficulty", "lapses", "last_review"):
                    w.pop(key, None)
                w.update(level=0, next_review=date.today().isoformat())
            self.store.update(words)
        else:
            raise ValueError

    def history(self, id):
        return self.store.history({"id": id})

    def start(self, mode, practice=False, source="", group="all", limit=None):
        if mode not in MODES:
            raise ValueError
        words = self.store.words()
        pool = session(words, mode, practice, source, group)
        options = pool if practice else words
        if mode == "choice" and len({w["fa"] for w in options}) < 2:
            return []
        size = self.settings()["limit"] if limit is None else int(limit)
        return [card(w, mode, options) for w in pool[:size or None]]

    def grade(self, word, mode, rating, practice, hints, retry, finishing=False, perfect=False):
        words = self.store.words()
        current = next((w for w in words if w["id"] == word["id"]), None)
        if current != word or mode not in MODES or rating not in RATINGS:
            raise ValueError
        ok = rating != "again"
        if ok and (hints or retry):
            rating = "hard"
        if not practice:
            current.update(schedule(current, rating))
        log = self.store.get("review_log", {})
        day = log.setdefault(date.today().isoformat(), [0, 0])
        day[0] += int(ok)
        day[1] += 1
        profile = self.profile()
        if day[1] == self.settings()["goal"]:
            profile["goal_hits"] += 1
        gain = (15 if mode == "type" else 10) if ok else 2
        if hints and ok:
            gain = 5
        if practice:
            gain //= 2
        elif finishing:
            gain += 10
            if perfect and ok:
                profile["perfect"] += 1
        profile["xp"] += gain
        award(profile, words, log)
        self.store.record(current, mode, rating, practice, hints, log, profile)
        result = dict(gain=gain, rating=rating)
        if not practice and not ok and not retry:
            result["retry"] = card(current, mode, words)
        return result
