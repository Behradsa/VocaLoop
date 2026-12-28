import json
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from vocab_trainer import dictionary
from vocab_trainer.learning import blank, choices, forecast, schedule, session
from vocab_trainer.storage import Store


def card(**fields):
    return dict({"en": "fun", "fa": "تفریح", "level": 0, "source": "Book 1",
                 "next_review": date.today().isoformat(), "example": "Fun is fun!"}, **fields)


class StorageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_import_only_once(self):
        legacy = {"words": [card()], "settings": {"theme": "dark"},
                  "profile": {"xp": 31}, "review_log": {"2026-01-03": [3, 5]}}
        for name, value in legacy.items():
            (self.folder / (name + ".json")).write_text(json.dumps(value), encoding="utf-8-sig")
        store = Store(self.folder)
        for key in ("profile", "settings", "review_log"):
            self.assertEqual(store.get(key), legacy[key])
        self.assertEqual(store.words()[0]["fa"], "تفریح")
        store.delete(store.words())
        self.assertEqual(Store(self.folder).words(), [])
        self.assertEqual(json.loads((self.folder / "words.json").read_text("utf-8-sig")), legacy["words"])

    def test_failed_migration_can_retry(self):
        file = self.folder / "words.json"
        file.write_text("[", encoding="utf8")
        with self.assertRaises(ValueError):
            Store(self.folder)
        file.write_text(json.dumps([card()]), encoding="utf8")
        self.assertEqual(len(Store(self.folder).words()), 1)

    def test_batch_is_atomic(self):
        store = Store(self.folder)
        words = [card(), card(fa="")]
        with self.assertRaises(ValueError):
            store.add_new(words)
        self.assertEqual(store.words(), [])
        self.assertNotIn("id", words[0])

    def test_history_and_restore(self):
        store = Store(self.folder)
        word = card()
        store.add_new([word])
        word.update(schedule(word, "easy"))
        store.record(word, "recall", "easy", False, 0, {"today": [1, 1]}, {"xp": 10})
        store.cache("fun", {"ipa": "/fʌn/"})
        path = store.backup(daily=True)
        store.delete([word])
        store.put("profile", {"xp": 999})
        self.assertEqual(store.backup(daily=True), path)
        store.restore(path)
        self.assertEqual(store.words(), [word])
        self.assertEqual(store.get("profile"), {"xp": 10})
        self.assertEqual(store.lookup("fun")["ipa"], "/fʌn/")
        self.assertEqual(store.history(word)[0][2], "easy")
        self.assertEqual(len(list(store.backups.glob("*.sqlite3"))), 2)

    def test_reject_invalid_backup(self):
        store = Store(self.folder)
        store.add_new([card()])
        path = self.folder / "bad.sqlite3"
        path.write_bytes(b"corrupt file content" * 50)
        with self.assertRaises((ValueError, sqlite3.Error)):
            store.restore(path)
        self.assertEqual(len(store.words()), 1)

    def test_practice_keeps_schedule(self):
        store = Store(self.folder)
        word = card()
        store.add_new([word])
        store.record(word, "type", "again", True, 1, {})
        self.assertEqual(store.words(), [word])
        self.assertEqual(store.history(word)[0][3:5], (1, 1))


class LearningTest(unittest.TestCase):
    def test_intervals(self):
        word = card(level=3)
        days = [schedule(word, r)["interval"] for r in ("again", "hard", "good", "easy")]
        self.assertEqual(days, sorted(set(days)))
        self.assertLess(schedule(card(difficulty=9, level=4), "good")["interval"],
                        schedule(card(difficulty=2, level=4), "good")["interval"])
        self.assertEqual(schedule(card(level=6, interval=350), "easy")["interval"], 365)
        self.assertEqual(schedule(word, "again")["lapses"], 1)

    def test_forecast(self):
        start = date(2026, 12, 31)
        words = [card(next_review=(start + timedelta(days=d)).isoformat()) for d in (-2, 0, 1, 6, 7)]
        self.assertEqual([n for _, n in forecast(words, start)], [2, 1, 0, 0, 0, 0, 1])

    def test_filters_and_order(self):
        weak = card(lapses=1, source="A", next_review="2020-01-01")
        later = card(level=5, next_review="2099-01-01")
        pool = [later, weak, card()]
        self.assertEqual(session(pool, "smart", limit=1), [weak])
        self.assertEqual(session(pool, "type", True, "A", "weak"), [weak])
        self.assertEqual(session(pool, "type", True, group="advanced"), [later])
        self.assertEqual(session(pool, "choice", True), [])

    def test_cloze_and_options(self):
        self.assertEqual(blank(card(example="Funny fun, FUN.")), "Funny ____, ____.")
        self.assertEqual(blank(card(en="C++", example="Learn C++.")), "Learn ____.")
        self.assertFalse(session([card(example="funny")], "cloze", True))
        self.assertCountEqual(choices(card(), [card(), card(), card(fa="دوست")]), ["تفریح", "دوست"])

    @patch("vocab_trainer.dictionary.fetch")
    def test_partial_lookup(self, fetch):
        fetch.side_effect = [OSError(), {"responseStatus": 200, "responseData": {"translatedText": "تفریح"}}]
        self.assertEqual(dictionary.online("fun"), {"fa": "تفریح"})
        fetch.side_effect = [[{"meanings": [{"partOfSpeech": "noun",
                                              "definitions": [{"definition": "enjoyment"}]}]}], OSError()]
        self.assertEqual(dictionary.online("fun")["definition"], "enjoyment")

