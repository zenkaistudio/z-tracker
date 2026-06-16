#!/usr/bin/env python3
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(DIR, "data.json")
PORT = 8765


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"leads": [], "potentials": []}
    with open(DATA_FILE, "r") as f:
        data = json.load(f)
    if isinstance(data, list):
        data = {"leads": data, "potentials": []}
    data.setdefault("leads", [])
    data.setdefault("potentials", [])
    return data


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/data":
            self._send_json(load_data())
            return
        if self.path == "/" or self.path == "":
            self.path = "/index.html"
        path = os.path.join(DIR, self.path.lstrip("/"))
        if os.path.isfile(path):
            self.send_response(200)
            if path.endswith(".html"):
                self.send_header("Content-Type", "text/html")
            elif path.endswith(".js"):
                self.send_header("Content-Type", "application/javascript")
            self.end_headers()
            with open(path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/api/data":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body)
            save_data(data)
            self._send_json({"ok": True})
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    if not os.path.exists(DATA_FILE):
        save_data({"leads": [], "potentials": []})
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Z Tracker running at http://127.0.0.1:{PORT}")
    server.serve_forever()
