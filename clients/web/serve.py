# -*- coding: utf-8 -*-
"""serve.py — the PC half of the #284 network viewer: a tiny HTTP server that hands
the iPhone the viewer page and the HLS stream the PC is sharing.

This is deliberately NOT #280 (the PC-side liveview receive-and-share). It only serves
two things over the local network, and it never opens a USB connection or talks to the
goggles (issue #284 "Safety"):

  * ``/``            -> ``index.html`` from this folder, the thin viewer the iPhone opens.
  * ``/stream/<f>``  -> a file from the ``--stream`` directory, the HLS folder (the
                        ``live.m3u8`` playlist and its ``.ts`` / ``.m4s`` segments) that
                        ffmpeg writes, or that #280 will write later.

Why a server of our own and not ``python -m http.server``: Safari only starts an HLS
playback when the playlist and the segments come back with the MPEG-TS media types
(``application/vnd.apple.mpegurl`` and ``video/MP2T``). The stock ``http.server`` guesses
from the suffix table and on a plain Windows/Python install serves ``.m3u8`` as
``application/octet-stream``, which Safari refuses. The map below pins those types.

Run it on the PC, next to the folder ffmpeg is writing::

    python clients/web/serve.py --stream <folder-with-live.m3u8>

then open ``http://<the-PC's-LAN-address>:8080/`` in Safari on the iPhone. The viewer
plays ``/stream/live.m3u8``; pass ``?src=`` to play a different playlist path.
"""
from __future__ import annotations

import argparse
import http.server
import os
import urllib.parse

# The media types Safari needs to accept an HLS playlist and its segments. Everything
# else falls back to octet-stream; the viewer page itself is served as HTML.
_MIME = {
    ".html": "text/html; charset=utf-8",
    ".m3u8": "application/vnd.apple.mpegurl",
    ".ts": "video/MP2T",
    ".m4s": "video/iso.segment",
    ".m4v": "video/mp4",
    ".mp4": "video/mp4",
    ".js": "text/javascript",
    ".css": "text/css",
}

_DEFAULT_STREAM_PATH = "/stream/live.m3u8"


def _mime_for(path: str) -> str:
    return _MIME.get(os.path.splitext(path)[1].lower(), "application/octet-stream")


def _safe_join(root: str, *parts: str) -> str | None:
    """Join parts under root and reject anything that climbs out of it (.. tricks)."""
    full = os.path.normpath(os.path.join(root, *parts))
    root_n = os.path.normpath(root)
    if full != root_n and not full.startswith(root_n + os.sep):
        return None
    return full


def _handler_class(stream_dir: str, web_root: str):
    """Build the request handler bound to the HLS folder and the viewer folder.

    A factory (rather than instance state) because ``BaseHTTPRequestHandler`` is
    instantiated by the server once per request and its ``__init__`` signature is fixed.
    """

    class ViewerHandler(http.server.BaseHTTPRequestHandler):
        server_version = "ShramkoGogglesLinkViewer/1.0"

        def do_GET(self) -> None:  # noqa: N802 (http.server naming)
            route = urllib.parse.urlparse(self.path).path
            if route in ("/", "/index.html"):
                self._send_file(os.path.join(web_root, "index.html"))
                return
            if route.startswith("/stream/"):
                rel = urllib.parse.unquote(route[len("/stream/"):])
                full = _safe_join(stream_dir, *rel.split("/")) if rel else None
                if full is None or not os.path.isfile(full):
                    self.send_error(404, "not in the stream folder")
                    return
                self._send_file(full)
                return
            self.send_error(404, "the viewer serves / and /stream/ only")

        def _send_file(self, path: str) -> None:
            try:
                with open(path, "rb") as fh:
                    body = fh.read()
            except OSError:
                self.send_error(404, "no such file")
                return
            self.send_response(200)
            self.send_header("Content-Type", _mime_for(path))
            # A live playlist must not be cached, or the iPhone keeps asking for a stale
            # window of segments; the segments themselves are immutable per name.
            self.send_header("Cache-Control", "no-cache" if path.endswith(".m3u8") else "public, max-age=3600")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:  # keep the console quiet
            pass

    return ViewerHandler


def make_server(stream_dir: str, web_root: str, host: str = "127.0.0.1", port: int = 0):
    """Return a non-running ``HTTPServer`` for the viewer + the HLS folder.

    ``port=0`` lets the OS pick a free port (the tests use this); the real port is then
    ``server.server_address[1]``. Call ``serve_forever()`` on it from a thread to run it.
    """
    return http.server.HTTPServer((host, port), _handler_class(stream_dir, web_root))


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Serve the #284 network viewer and its HLS stream folder.")
    ap.add_argument("--stream", required=True, help="the folder holding live.m3u8 and its segments")
    ap.add_argument("--host", default="0.0.0.0", help="bind address (default 0.0.0.0 so the iPhone can reach it)")
    ap.add_argument("--port", type=int, default=8080, help="port (default 8080)")
    args = ap.parse_args()

    stream_dir = os.path.abspath(args.stream)
    if not os.path.isfile(os.path.join(stream_dir, "live.m3u8")):
        print(f"warning: no live.m3u8 in {stream_dir} yet - start ffmpeg first; the viewer will wait.")

    httpd = make_server(stream_dir, here, args.host, args.port)
    bound_host, bound_port = httpd.server_address[0], httpd.server_address[1]
    print(f"Serving the viewer on http://{bound_host}:{bound_port}/  (stream at /stream/live.m3u8).")
    print("Open that address in Safari on a phone on the same Wi-Fi. Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())