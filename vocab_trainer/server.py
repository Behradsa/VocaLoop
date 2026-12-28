"""HTTP transport for the static web client and same-origin local API."""
import argparse
import csv
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from . import autostart, dictionary, notifier, shortcut
from .paths import IS_WIN, RESOURCE_DIR
from .service import Trainer
from .storage import Store

WEB = RESOURCE_DIR.parent / "web"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript",
         ".svg": "image/svg+xml", ".woff2": "font/woff2"}
FILES = {"/" + p.relative_to(WEB).as_posix(): p for p in WEB.rglob("*") if p.suffix in TYPES}
FILES["/"] = WEB / "index.html"


def identity(store):
    return hashlib.sha256(os.fsencode(store.path.resolve())).hexdigest().encode()


class Server(ThreadingHTTPServer):
    def __init__(self, store, port, *, container=False):
        self.container = container
        super().__init__(("0.0.0.0" if container else "127.0.0.1", port), Handler)
        # Docker forwards the browser's original Host header, including the published port.
        public_port = int(os.getenv("VOCAB_PORT", self.server_port)) if container else self.server_port
        self.origin = f"http://127.0.0.1:{public_port}"
        self.hosts = {f"127.0.0.1:{public_port}", f"localhost:{public_port}"}
        if container:
            self.hosts.add(f"127.0.0.1:{self.server_port}")  # Internal health check
        self.store = store
        self.lock = threading.Lock()
        self.active = time.monotonic()
        trainer = Trainer(store)
        self.actions = {name: getattr(trainer, name) for name in
                        ("state", "configure", "save", "starter", "import_csv", "change",
                         "history", "start", "grade")}

    def dispatch(self, action, data):
        if self.container and action in {"startup", "shortcut", "notification", "folder"}:
            raise ValueError("Desktop integrations are unavailable in Docker")
        if action == "ping":
            if not self.container:
                (self.store.folder / ".web_alive").touch()
            return
        if action == "lookup":
            term = data["term"].strip().casefold()
            result = dictionary.local(term, self.store)
            if data.get("online"):
                fetched = dictionary.online(term)
                if fetched:
                    result.update(fetched)
                    with self.lock:
                        self.store.cache(term, result)
                else:
                    return {"failed": True, "fields": result}
            return {"fields": result}
        if action == "startup":
            return autostart.enable() if data["enabled"] else autostart.disable()
        if action == "shortcut":
            return shortcut.create()
        if action == "notification":
            return notifier.send_test()
        if action == "folder":
            if IS_WIN:
                os.startfile(self.store.folder)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open",
                                  str(self.store.folder)])
            return
        with self.lock:
            if action == "backup":
                return self.store.backup().read_bytes()
            if action == "restore":
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "upload.sqlite3"
                    path.write_bytes(data)
                    self.store.restore(path)
                return
            result = self.actions[action](**data)
            if action == "state":
                result["desktop"] = not self.container
            return result


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def log_message(self, *args):
        # Heartbeats run continuously, including in console-free builds.
        pass

    def send(self, body, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        return self.headers.get("Host") in self.server.hosts

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path == "/health":
            return self.send(identity(self.server.store), "text/plain")
        path = FILES.get(self.path)
        if not path:
            return self.send_error(404)
        self.send(path.read_bytes(), TYPES[path.suffix])

    def do_POST(self):
        if (not self.allowed() or self.headers.get("Origin") != "http://" + self.headers["Host"] or
                self.headers.get("X-Vocab") != "1" or not self.path.startswith("/api/")):
            return self.send_error(403)
        action = self.path[5:]
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 100 * 1024 * 1024:
                return self.send_error(413)
            raw = self.rfile.read(size)
            data = raw if action == "restore" else json.loads(raw)
            self.server.active = time.monotonic()
            result = self.server.dispatch(action, data)
        except (ValueError, KeyError, TypeError, AttributeError, sqlite3.Error, csv.Error):
            return self.send(b'{"error":"invalid"}', status=400)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            return self.send(b'{"error":"unavailable"}', status=500)
        if isinstance(result, bytes):
            self.send(result, "application/octet-stream")
        else:
            self.send(json.dumps(result).encode())


def run_server(args):
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--container", action="store_true",
                        help="Listen on the container network without browser or desktop integration")
    parser.add_argument("--review", action="store_true")
    options = parser.parse_args(args)
    if options.container:
        options.no_browser = True
    store = Store()
    store.backup(daily=True)
    route = "/#review" if options.review else "/"
    try:
        server = Server(store, options.port, container=options.container)
    except OSError:
        if options.no_browser:
            raise
        origin = f"http://127.0.0.1:{options.port}"
        try:
            with urlopen(origin + "/health", timeout=1) as response:
                if response.read(64) == identity(store):
                    webbrowser.open(origin + route)
                    return
        except OSError:
            pass
        server = Server(store, 0)
    with server:
        if sys.stdout:
            print(server.origin + route, flush=True)
        if not options.no_browser:
            webbrowser.open(server.origin + route)
        server.timeout = 2
        try:
            while options.no_browser or time.monotonic() - server.active < 300:
                server.handle_request()
        except KeyboardInterrupt:
            pass
