# -*- coding: utf-8 -*-
"""Tests for the #284 network viewer's PC side (``serve.py``).

The viewer is a thin client, so what is testable on a PC without an iPhone is the half
that serves: that the PC hands the phone the viewer page and the HLS playlist / segments
with the media types Safari requires, and that it refuses anything that is not the
viewer or the stream folder. The client never opens a USB connection and never talks to
the goggles (issue #284 "Safety"), so none of this touches a device.

Run with the file's own path (the repo's pytest.ini only collects ``tests/``)::

    python -X utf8 -m pytest clients/web/test_viewer.py -q
"""
import http.client
import importlib.util
import os
import tempfile
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_serve():
    # Load serve.py by path so the test does not depend on sys.path or the repo conftest.
    spec = importlib.util.spec_from_file_location("web_serve_under_test", os.path.join(HERE, "serve.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def viewer_server():
    """A running viewer server over a throwaway HLS folder; yields its port."""
    serve = _load_serve()
    tmp = tempfile.TemporaryDirectory()
    stream_dir = tmp.name
    with open(os.path.join(stream_dir, "live.m3u8"), "w", encoding="utf-8") as fh:
        fh.write("#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:1\n#EXTINF:1.0,\nsegment0.ts\n#EXT-X-ENDLIST\n")
    with open(os.path.join(stream_dir, "segment0.ts"), "wb") as fh:
        fh.write(b"\x47" + bytes(187))  # one fake 188-byte MPEG-TS packet
    httpd = serve.make_server(stream_dir, HERE, "127.0.0.1", 0)
    port = httpd.server_address[1]
    thr = threading.Thread(target=httpd.serve_forever, daemon=True)
    thr.start()
    try:
        yield port
    finally:
        httpd.shutdown()
        httpd.server_close()
        thr.join(timeout=5)
        tmp.cleanup()


def _get(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", path)
    resp = conn.getresponse()
    body = resp.read()
    ctype = resp.getheader("Content-Type", "")
    status = resp.status
    conn.close()
    return status, ctype, body


def test_the_viewer_page_is_served_as_html(viewer_server):
    status, ctype, body = _get(viewer_server, "/")
    assert status == 200
    assert ctype.startswith("text/html")
    assert b"<video" in body  # the page really is the player, not a directory listing


def test_the_playlist_and_segment_carry_the_media_types_safari_needs(viewer_server):
    # Without these exact types Safari refuses to start an HLS playback.
    status, ctype, _ = _get(viewer_server, "/stream/live.m3u8")
    assert status == 200
    assert ctype == "application/vnd.apple.mpegurl"
    status, ctype, body = _get(viewer_server, "/stream/segment0.ts")
    assert status == 200
    assert ctype == "video/MP2T"
    assert len(body) == 188


def test_anything_that_is_not_the_viewer_or_the_stream_is_refused(viewer_server):
    assert _get(viewer_server, "/stream/missing.ts")[0] == 404
    # A .. that would climb out of the stream folder must not escape it.
    assert _get(viewer_server, "/stream/../serve.py")[0] == 404
    assert _get(viewer_server, "/etc/passwd")[0] == 404