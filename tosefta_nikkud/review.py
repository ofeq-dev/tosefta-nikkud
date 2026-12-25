"""Serve the review page on this computer, saving each answer straight into corrections.tsv."""

import json
import os
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from .tables import update_corrections


class Handler(BaseHTTPRequestHandler):
    """`server.rebuild()` runs the tool again and returns (result, page)."""

    def log_message(self, *args):
        pass

    def reply(self, status, body, kind="application/json"):
        body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        # Refuse other names for this address, so no website can reach the page through the browser.
        return self.headers.get("Host") in self.server.hosts

    def do_GET(self):
        if not self.local():
            return self.reply(403, "{}")
        if self.path == "/":
            return self.reply(200, self.server.rebuild()[1], "text/html")
        if self.path == "/pointed.txt":
            return self.reply(200, self.server.rebuild()[0].output, "text/plain")
        self.reply(404, "{}")

    def do_POST(self):
        if not self.local() or self.headers.get("X-Token") != self.server.token:
            return self.reply(403, "{}")
        if self.path != "/answers":
            return self.reply(404, "{}")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            changes = {str(k): v and (str(v[0]), str(v[1])) for k, v in body.items()}
            update_corrections(self.server.corrections, changes)
        except (ValueError, AttributeError, IndexError, KeyError, TypeError) as e:
            return self.reply(400, json.dumps({"error": str(e)}))
        self.reply(200, "{}")


def make_server(masekhet_dir, rebuild, port=0):
    """`rebuild(token)` -> (result, page)."""
    server = HTTPServer(("127.0.0.1", port), Handler)
    server.token = secrets.token_urlsafe(16)
    server.hosts = {f"{h}:{server.server_port}" for h in ("127.0.0.1", "localhost")}
    server.corrections = os.path.join(masekhet_dir, "corrections.tsv")
    server.rebuild = lambda: rebuild(server.token)
    return server


def serve(masekhet_dir, rebuild):
    server = make_server(masekhet_dir, rebuild)
    url = f"http://localhost:{server.server_port}/"
    print(f"Review page: {url}\nAnswers are saved as you go. Press Ctrl+C when you're done.", flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
