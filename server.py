#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Armor Sandbox local server.

Serves the game web build extracted from the Android APK to a local browser.

Why a custom server instead of `python -m http.server`:
  * sends COOP/COEP headers so the page is cross-origin isolated, which lets the
    physics engine use SharedArrayBuffer worker threads (much faster);
  * supports HTTP Range requests, needed for the intro .mp4;
  * maps every asset to a correct MIME type (ES modules must not be text/plain);
  * binds 127.0.0.1 only, so nothing is exposed to the local network;
  * shuts itself down after a long idle period so no process is left behind.
"""

from __future__ import annotations

import argparse
import os
import re
import socket
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

MIME = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".wasm": "application/wasm",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
}

LAST_HIT = time.monotonic()
ROOT = os.getcwd()


def touch() -> None:
    global LAST_HIT
    LAST_HIT = time.monotonic()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ArmorSandboxLocal/1.0"

    # ---- helpers -------------------------------------------------------
    def _common_headers(self) -> None:
        # Cross-origin isolation: enables SharedArrayBuffer + Atomics threads.
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")

    def _resolve(self) -> str | None:
        path = unquote(urlparse(self.path).path)
        if path.endswith("/"):
            path += "index.html"
        # Normalise away "..", "//", drive letters, etc.
        rel = os.path.normpath(path.lstrip("/\\"))
        if rel.startswith("..") or os.path.isabs(rel):
            return None
        full = os.path.join(ROOT, rel)
        if not os.path.isfile(full):
            return None
        return full

    def _not_found(self) -> None:
        body = b"404 Not Found"
        self.send_response(404)
        self._common_headers()
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _serve(self, body_only: bool) -> None:
        touch()
        full = self._resolve()
        if full is None:
            self._not_found()
            return
        try:
            size = os.path.getsize(full)
            ctype = MIME.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
            start, end = 0, size - 1
            status = 200
            rng = self.headers.get("Range")
            if rng:
                m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
                if m and (m.group(1) or m.group(2)):
                    if m.group(1):
                        start = int(m.group(1))
                        end = int(m.group(2)) if m.group(2) else size - 1
                    else:  # suffix range: last N bytes
                        start = max(0, size - int(m.group(2)))
                    if start >= size:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self._common_headers()
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    end = min(end, size - 1)
                    status = 206

            length = end - start + 1
            self.send_response(status)
            self._common_headers()
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(length))
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if body_only or self.command == "HEAD":
                return
            with open(full, "rb") as fh:
                fh.seek(start)
                remaining = length
                chunk = 64 * 1024
                while remaining > 0:
                    data = fh.read(min(chunk, remaining))
                    if not data:
                        break
                    self.wfile.write(data)
                    remaining -= len(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            _log("ERROR serving %s\n%s" % (self.path, traceback.format_exc()))
            try:
                self._not_found()
            except Exception:
                pass

    # ---- verbs ---------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        self._serve(body_only=False)

    def do_HEAD(self) -> None:  # noqa: N802
        self._serve(body_only=True)

    def log_message(self, fmt: str, *args) -> None:  # quieter, no per-request file
        _log("%s - %s" % (self.address_string(), fmt % args))

    # Browsers drop connections all the time (preconnects, cancelled range requests).
    # Those are not interesting and must not print tracebacks into the launcher log.
    def handle_one_request(self) -> None:
        try:
            super().handle_one_request()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError):
            self.close_connection = True


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError)):
            return
        super().handle_error(request, client_address)


LOG_PATH = ""  # set in main(), next to the launcher's own logs


def _log(msg: str) -> None:
    if not LOG_PATH:
        return
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def _port_free(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _idle_watchdog(timeout: float) -> None:
    while True:
        time.sleep(30)
        if timeout > 0 and time.monotonic() - LAST_HIT > timeout:
            _log("idle timeout, exiting")
            os._exit(0)


def main() -> int:
    global ROOT, LOG_PATH
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--port", type=int, default=0, help="0 = pick the first free port")
    ap.add_argument("--start-port", type=int, default=43110)
    ap.add_argument("--idle-timeout", type=float, default=1800.0, help="seconds; 0 disables")
    args = ap.parse_args()

    app_dir = os.path.abspath(args.root)
    ROOT = os.path.join(app_dir, "site")
    if not os.path.isfile(os.path.join(ROOT, "index.html")):
        print("ERROR: site/index.html not found in %s" % ROOT, file=sys.stderr)
        return 2
    LOG_PATH = os.path.join(app_dir, ".state", "server.log")

    port = args.port
    if port <= 0:
        port = 0
        for candidate in range(args.start_port, args.start_port + 60):
            if _port_free(candidate):
                port = candidate
                break
        if port == 0:
            print("ERROR: no free port found", file=sys.stderr)
            return 3

    Server.allow_reuse_address = True
    httpd = Server(("127.0.0.1", port), Handler)
    port = httpd.server_address[1]

    _log("serving %s on http://127.0.0.1:%d/ (pid %d)" % (ROOT, port, os.getpid()))

    threading.Thread(target=_idle_watchdog, args=(args.idle_timeout,), daemon=True).start()

    # The launcher parses this line.
    print("LISTENING http://127.0.0.1:%d/" % port, flush=True)
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
