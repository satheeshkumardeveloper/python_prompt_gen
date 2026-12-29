import csv
import json
import shlex
import subprocess
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

BASE = Path(__file__).resolve().parent
SCRIPT = BASE / "Prompt-3.0.py"
PAGE = BASE / "index.html"
EDIT_PAGE = BASE / "edit.html"
# Top-level keys Prompt-3.0.py reads from a data file.
REQUIRED_KEYS = {"blouses", "categories", "character", "leads", "locations", "midriffs", "negative", "params", "petticoats", "poses"}
run_lock = threading.Lock()


def csv_path(name):
    path = (BASE / unquote(name)).resolve()
    if path.parent != BASE or path.suffix.lower() != ".csv" or not path.is_file():
        raise FileNotFoundError(name)
    return path


def list_csvs():
    items = []
    for p in sorted(BASE.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True):
        st = p.stat()
        with p.open(newline="", encoding="utf-8") as f:
            rows = sum(1 for r in csv.reader(f) if r)
        items.append({
            "name": p.name,
            "size": st.st_size,
            "modified": datetime.fromtimestamp(st.st_mtime).strftime("%d-%m-%Y %H:%M"),
            "rows": max(rows - 1, 0),
        })
    return items


def list_jsons():
    return sorted(p.name for p in BASE.glob("*.json"))


def json_path(name):
    path = (BASE / unquote(name)).resolve()
    if path.parent != BASE or path.suffix.lower() != ".json" or not path.is_file():
        raise FileNotFoundError(name)
    return path


def read_json(name):
    path = json_path(name)
    return {"name": path.name, "content": path.read_text(encoding="utf-8")}


def read_csv(name):
    path = csv_path(name)
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return {"name": path.name, "headers": rows[0] if rows else [], "rows": rows[1:]}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlparse(self.path).path
        try:
            if path in ("/", "/index.html"):
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path == "/api/csv":
                self._json(200, list_csvs())
            elif path == "/api/json":
                self._json(200, list_jsons())
            elif path.startswith("/api/json/"):
                try:
                    self._json(200, read_json(path[len("/api/json/"):]))
                except FileNotFoundError:
                    self._json(404, {"error": "json not found"})
            elif path in ("/edit", "/edit.html"):
                self._send(200, EDIT_PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path.startswith("/api/csv/"):
                self._json(200, read_csv(path[len("/api/csv/"):]))
            elif path.startswith("/files/"):
                self._send(200, csv_path(path[len("/files/"):]).read_bytes(), "text/csv; charset=utf-8")
            else:
                self._json(404, {"error": "not found"})
        except FileNotFoundError:
            self._json(404, {"error": "csv not found"})

    def do_DELETE(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/csv/"):
            self._json(404, {"error": "not found"})
            return
        name = path[len("/api/csv/"):]
        try:
            csv_path(name).unlink()
        except FileNotFoundError:
            self._json(404, {"error": "csv not found"})
            return
        self._json(200, {"deleted": unquote(name)})

    def do_PUT(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/json/"):
            self._json(404, {"error": "not found"})
            return
        try:
            target = json_path(path[len("/api/json/"):])
        except FileNotFoundError:
            self._json(404, {"error": "json not found"})
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            content = json.loads(self.rfile.read(length) or b"{}").get("content")
        except (ValueError, AttributeError) as e:
            self._json(400, {"error": f"invalid request: {e}"})
            return
        if not isinstance(content, str):
            self._json(400, {"error": "content must be a string"})
            return
        try:
            data = json.loads(content)
        except ValueError as e:
            self._json(400, {"error": f"invalid JSON: {e}"})
            return
        if not isinstance(data, dict):
            self._json(400, {"error": "top level must be a JSON object"})
            return
        missing = sorted(REQUIRED_KEYS - data.keys())
        if missing:
            self._json(400, {"error": f"missing keys: {', '.join(missing)}"})
            return
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(target)
        self._json(200, {"saved": target.name})

    def do_POST(self):
        if urlparse(self.path).path != "/api/run":
            self._json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            raw = json.loads(self.rfile.read(length) or b"{}").get("args", "")
            args = raw if isinstance(raw, list) else shlex.split(raw)
            if not all(isinstance(a, str) for a in args):
                raise TypeError("arguments must be strings")
        except (ValueError, AttributeError, TypeError) as e:
            self._json(400, {"error": f"invalid command: {e}"})
            return
        with run_lock:
            try:
                proc = subprocess.run(
                    [sys.executable, str(SCRIPT), *args],
                    cwd=BASE, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                )
            except subprocess.TimeoutExpired:
                self._json(504, {"error": "generator timed out after 600 seconds"})
                return
        self._json(200, {
            "command": " ".join(["python3", SCRIPT.name, *args]),
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        })


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Prompt Studio running at http://127.0.0.1:{port}")
    server.serve_forever()
