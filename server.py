#!/usr/bin/env python3
"""Squabble — local panel chat.

Run:  python3 server.py
Open: http://localhost:8765
"""
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8765
ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/":
            path = "/index.html"
        rel = path.lstrip("/")
        if not rel or ".." in rel.split("/"):
            self._send(403, b"forbidden", "text/plain")
            return
        full = os.path.normpath(os.path.join(ROOT, rel))
        allowed_ext = {".html", ".css", ".js", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}
        if (not full.startswith(ROOT)
                or not os.path.isfile(full)
                or os.path.splitext(full)[1].lower() not in allowed_ext):
            self._send(404, b"not found", "text/plain")
            return
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype)

    def do_POST(self):
        if self.path != "/api/call":
            self._send(404, b"not found", "text/plain")
            return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            self._send(400, json.dumps({"error": "invalid json"}))
            return

        url = req.get("url")
        headers = req.get("headers", {}) or {}
        body = req.get("body")
        method = req.get("method", "POST")
        if not url:
            self._send(400, json.dumps({"error": "missing url"}))
            return

        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=180) as resp:
                self._send(resp.status, resp.read())
        except urllib.error.HTTPError as e:
            try:
                err_body = e.read()
            except Exception:
                err_body = json.dumps({"error": str(e)}).encode("utf-8")
            self._send(e.code, err_body)
        except Exception as e:
            self._send(502, json.dumps({"error": str(e)}))


if __name__ == "__main__":
    print(f"Squabble running at http://localhost:{PORT}")
    print("Ctrl+C to stop.")
    try:
        HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nbye.")
