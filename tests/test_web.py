"""Exercise the browser API over a real loopback socket with isolated data."""
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

from vocab_trainer.server import Server
from vocab_trainer.storage import Store


class BrowserAPI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(tmp.name)
        self.server = Server(self.store, 0)
        thread = threading.Thread(target=self.server.serve_forever, args=(.02,), daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, path, body=None, expected=200, **headers):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            conn.request("GET" if body is None else "POST", path, body,
                         {"Origin": self.server.origin, "X-Vocab": "1", **headers})
            res = conn.getresponse()
            self.assertEqual(res.status, expected)
            return res.read()
        finally:
            conn.close()

    def api(self, endpoint, **data):
        return json.loads(self.request("/api/" + endpoint, json.dumps(data)))

    def test_static_and_origin(self):
        self.assertIn(b'dir="rtl"', self.request("/"))
        self.assertIn(b"import", self.request("/app.js"))
        self.request("/vocab.sqlite3", expected=404)
        self.request("/../profile.json", expected=404)
        self.request("/api/starter", "{}", 403, Origin="http://example.org")
        self.request("/api/starter", "{}", 403, Host="example.org")
        self.assertEqual(self.store.words(), [])

    @patch.dict("os.environ", VOCAB_PORT="18876")
    def test_container_port_and_desktop_isolation(self):
        with Server(self.store, 0, container=True) as server:
            self.assertEqual(server.origin, "http://127.0.0.1:18876")
            self.assertIn("localhost:18876", server.hosts)
            self.assertIn(f"127.0.0.1:{server.server_port}", server.hosts)
            self.assertFalse(server.dispatch("state", {})["desktop"])
            for action in ("startup", "shortcut", "notification", "folder"):
                with self.assertRaises(ValueError):
                    server.dispatch(action, {})

    def test_localhost_requires_matching_origin(self):
        host = f"localhost:{self.server.server_port}"
        self.request("/api/state", "{}", 403, Host=host)
        self.request("/api/state", "{}", Host=host, Origin="http://" + host)

    def test_library_and_backup(self):
        result = self.api("import_csv", content='en,fa,example\napple,سیب,"Red, green"\nAPPLE,سیب\nbad', source="A")
        self.assertEqual(result, dict(saved=1, duplicates=1, invalid=1))
        word, = self.api("state")["words"]
        self.assertEqual(word["example"], "Red, green")
        self.api("save", entries=[dict(en="apple", fa="سیب قرمز")], edit=word["id"])
        backup = self.request("/api/backup", "{}")
        self.api("change", action="delete", ids=[word["id"]])
        self.assertEqual(self.store.words(), [])
        self.request("/api/restore", backup)
        self.assertEqual(self.store.words()[0]["fa"], "سیب قرمز")

    def test_review_retry_and_stale_submission(self):
        self.api("starter")
        first, = self.api("start", mode="recall", limit=1)
        data = dict(word=first["word"], mode="recall", rating="again", practice=False,
                    hints=0, retry=False)
        again = self.api("grade", **data)["retry"]
        self.request("/api/grade", json.dumps(data), 400)
        data.update(word=again["word"], retry=True)
        self.assertNotIn("retry", self.api("grade", **data))
        self.assertEqual(len(self.api("history", id=data["word"]["id"])), 2)
        self.api("change", action="reset", ids=[data["word"]["id"]])
        self.assertEqual(len(self.api("start", mode="smart")), 12)

    def test_practice_and_hints(self):
        self.api("starter")
        self.api("configure", mode="smart", theme="dark", goal=1, limit=1,
                 name="test", sound=False, speak=False)
        before = self.store.words()
        for mode in ("choice", "type", "listen", "cloze", "smart"):
            card, = self.api("start", mode=mode, practice=True)
            result = self.api("grade", word=card["word"], mode=card["mode"], rating="easy",
                              hints=1, retry=False, practice=True)
            self.assertEqual(result["rating"], "hard")
        self.assertEqual(self.store.words(), before)
        profile = self.api("state")["profile"]
        self.assertEqual(profile["goal_hits"], 1)
        self.assertIn("goal", profile["badges"])

    @patch("vocab_trainer.dictionary.online", return_value={"fa": "درخت"})
    def test_dictionary(self, online):
        self.assertEqual(self.api("lookup", term="happy")["fields"]["fa"], "خوشحال")
        self.api("lookup", term="Tree", online=True)
        self.assertEqual(self.api("lookup", term="tree")["fields"]["fa"], "درخت")
        online.assert_called_once_with("tree")
