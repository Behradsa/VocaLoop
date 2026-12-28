"""Local data store. Legacy files are read once and never changed."""
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from .paths import DATA_DIR

SCHEMA = {
    "words": "id TEXT PRIMARY KEY, data TEXT NOT NULL",
    "state": "name TEXT PRIMARY KEY, data TEXT NOT NULL",
    "history": """word_id TEXT, reviewed TEXT, mode TEXT, rating TEXT,
                  practice INTEGER, hints INTEGER, next_review TEXT""",
    "dictionary": "term TEXT PRIMARY KEY, data TEXT NOT NULL",
}
LEGACY = ("settings", "profile", "review_log")


def encode(value):
    return json.dumps(value, ensure_ascii=False)


def validate_word(word):
    if not all(isinstance(word.get(k), str) and word[k].strip() for k in ("en", "fa")):
        raise ValueError("Invalid vocabulary entry")
    date.fromisoformat(word["next_review"])
    if word["level"] not in range(7):
        raise ValueError("Invalid word level")


class Store:
    def __init__(self, folder=DATA_DIR):
        self.folder = Path(folder)
        self.path = self.folder / "vocab.sqlite3"
        self.backups = self.folder / "backups"
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                self._migrate(db)
            elif version != 1:
                raise ValueError("Unsupported database version")

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def _migrate(self, db):
        for table, columns in SCHEMA.items():
            db.execute(f"CREATE TABLE {table} ({columns})")
        db.execute("CREATE INDEX by_word ON history(word_id, reviewed)")
        for name in (*LEGACY, "words"):
            path = self.folder / (name + ".json")
            if not path.exists():
                continue
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if name == "words":
                if not isinstance(data, list):
                    raise ValueError("Expected a list in words.json")
                for word in data:
                    self._insert(db, word)
            else:
                if not isinstance(data, dict):
                    raise ValueError(f"Expected an object in {path.name}")
                self._put(db, name, data)
        db.execute("PRAGMA user_version=1")

    def get(self, name, default=None):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT data FROM state WHERE name=?", (name,)).fetchone()
            return json.loads(row[0]) if row else default

    @staticmethod
    def _put(db, name, data):
        db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (name, encode(data)))

    def put(self, name, data):
        with self.transaction() as db:
            self._put(db, name, data)

    def words(self):
        with closing(sqlite3.connect(self.path)) as db:
            return [json.loads(row[0]) for row in db.execute("SELECT data FROM words ORDER BY rowid")]

    @staticmethod
    def _insert(db, word):
        validate_word(word)
        word["id"] = uuid4().hex
        db.execute("INSERT INTO words VALUES (?,?)", (word["id"], encode(word)))

    def add_new(self, words):
        pending = [w for w in words if "id" not in w]
        copies = [dict(w) for w in pending]
        with self.transaction() as db:
            for word in copies:
                self._insert(db, word)
        for word, saved in zip(pending, copies):
            word.update(saved)

    @staticmethod
    def _update(db, word):
        validate_word(word)
        if not db.execute("UPDATE words SET data=? WHERE id=?", (encode(word), word["id"])).rowcount:
            raise ValueError("Word no longer exists")

    def update(self, words):
        with self.transaction() as db:
            for word in words:
                self._update(db, word)

    def delete(self, words):
        with self.transaction() as db:
            db.executemany("DELETE FROM words WHERE id=?", [(w["id"],) for w in words])

    def record(self, word, mode, rating, practice, hints, log, profile=None):
        with self.transaction() as db:
            if not practice:
                self._update(db, word)
            db.execute("INSERT INTO history VALUES (?,?,?,?,?,?,?)",
                       (word["id"], datetime.now().isoformat(), mode, rating,
                        practice, hints, word["next_review"]))
            self._put(db, "review_log", log)
            if profile is not None:
                self._put(db, "profile", profile)

    def history(self, word):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("""SELECT reviewed,mode,rating,practice,hints,next_review
                FROM history WHERE word_id=? ORDER BY reviewed DESC""", (word["id"],)).fetchall()

    def lookup(self, term):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT data FROM dictionary WHERE term=?", (term,)).fetchone()
            return json.loads(row[0]) if row else {}

    def cache(self, term, data):
        with self.transaction() as db:
            db.execute("INSERT OR REPLACE INTO dictionary VALUES (?,?)", (term, encode(data)))

    def backup(self, daily=False):
        self.backups.mkdir(exist_ok=True)
        name = "daily-" + date.today().isoformat() if daily else datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        target = self.backups / (name + ".sqlite3")
        if daily and target.exists():
            return target
        tmp = self.backups / (uuid4().hex + ".tmp")
        try:
            with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(tmp)) as dst:
                src.backup(dst)
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)
        if daily:
            for old in sorted(self.backups.glob("daily-????-??-??.sqlite3"))[:-7]:
                old.unlink(missing_ok=True)
        return target

    def restore(self, path):
        # Import only known data tables. Never execute schema supplied by a backup.
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as src:
            src.execute("PRAGMA trusted_schema=OFF")
            if (src.execute("PRAGMA user_version").fetchone()[0] != 1 or
                    src.execute("PRAGMA integrity_check").fetchone()[0] != "ok"):
                raise ValueError("Invalid backup")
            rows = {table: src.execute(f"SELECT * FROM {table}").fetchall() for table in SCHEMA}
        for key, raw in rows["words"]:
            word = json.loads(raw)
            validate_word(word)
            if key != word["id"]:
                raise ValueError("Invalid word ID")
        for key, raw in rows["state"] + rows["dictionary"]:
            if not isinstance(json.loads(raw), dict):
                raise ValueError("Invalid backup data")
        self.backup()
        with self.transaction() as db:
            for table, data in rows.items():
                db.execute(f"DELETE FROM {table}")
                if data:
                    marks = ",".join("?" for _ in data[0])
                    db.executemany(f"INSERT INTO {table} VALUES ({marks})", data)

