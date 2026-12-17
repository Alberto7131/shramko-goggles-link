# -*- coding: utf-8 -*-
"""Tests for the #284 network viewer's PC side (``clients/web/serve.py``) and its page.

The viewer is a thin client, so what is testable on a PC without an iPhone is the half
that serves: that the PC hands the phone the viewer page and the HLS playlist / segments
with the media types Safari requires, that it refuses anything that is not the viewer or
the stream folder, and who can reach it at all. The client never opens a USB connection
and never talks to the goggles (issue #284 "Safety"), so none of this touches a device.

Network rule of the project (public-surface p. 2): no port is open to the network without
an explicit act of the person. So the server listens on 127.0.0.1 unless ``--lan`` is
given, and no test here binds anything but 127.0.0.1.
"""
import http.client
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "clients", "web")


def _load_serve():
    # Load serve.py by path: clients/web is not a package and is not on sys.path.
    spec = importlib.util.spec_from_file_location("web_serve_under_test", os.path.join(WEB, "serve.py"))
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
    httpd = serve.make_server(stream_dir, WEB, "127.0.0.1", 0)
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


def _get(port, path, timeout=5):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    conn.request("GET", path)
    resp = conn.getresponse()
    body = resp.read()
    headers = {k.lower(): v for k, v in resp.getheaders()}
    status = resp.status
    conn.close()
    return status, headers.get("content-type", ""), body, headers


def test_the_viewer_page_is_served_as_html(viewer_server):
    status, ctype, body, _ = _get(viewer_server, "/")
    assert status == 200
    assert ctype.startswith("text/html")
    assert b"<video" in body  # the page really is the player, not a directory listing


def test_the_playlist_and_segment_carry_the_media_types_safari_needs(viewer_server):
    # Without these exact types Safari refuses to start an HLS playback.
    status, ctype, _, _ = _get(viewer_server, "/stream/live.m3u8")
    assert status == 200
    assert ctype == "application/vnd.apple.mpegurl"
    status, ctype, body, _ = _get(viewer_server, "/stream/segment0.ts")
    assert status == 200
    assert ctype == "video/MP2T"
    assert len(body) == 188


def test_anything_that_is_not_the_viewer_or_the_stream_is_refused(viewer_server):
    assert _get(viewer_server, "/stream/missing.ts")[0] == 404
    # A .. that would climb out of the stream folder must not escape it.
    assert _get(viewer_server, "/stream/../serve.py")[0] == 404
    assert _get(viewer_server, "/etc/passwd")[0] == 404


def test_no_answer_lets_another_web_page_read_the_stream(viewer_server):
    # The page and the stream share one origin; a wildcard CORS header would let any page
    # open in a browser on the same network read the stream with a script.
    for path in ("/", "/stream/live.m3u8", "/stream/segment0.ts"):
        headers = _get(viewer_server, path)[3]
        assert "access-control-allow-origin" not in headers, path


def test_a_stalled_client_does_not_hold_the_others(viewer_server):
    # Safari asks for the playlist and segments in parallel; a single-threaded server
    # would sit in the first, silent connection and never answer the second.
    stalled = socket.create_connection(("127.0.0.1", viewer_server), timeout=5)
    try:
        stalled.sendall(b"GET / HTTP/1.1\r\n")  # the request line, then nothing more
        time.sleep(0.3)  # let the server pick the stalled connection up first
        assert _get(viewer_server, "/stream/live.m3u8", timeout=3)[0] == 200
    finally:
        stalled.close()


def _run_main(monkeypatch, capsys, extra_args, lan_addrs=("192.168.1.23",)):
    """Run serve.main() with a fake make_server that binds nothing; return (host, port, stdout)."""
    serve = _load_serve()
    seen = {}

    class _FakeServer:
        def __init__(self, host, port):
            self.server_address = (host, port)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    def fake_make_server(*args, **kwargs):
        host = args[2] if len(args) > 2 else kwargs.get("host")
        port = args[3] if len(args) > 3 else kwargs.get("port")
        seen["host"], seen["port"] = host, port
        return _FakeServer(host, port)

    monkeypatch.setattr(serve, "make_server", fake_make_server)
    if hasattr(serve, "lan_addresses"):
        monkeypatch.setattr(serve, "lan_addresses", lambda: list(lan_addrs))
    tmp = tempfile.mkdtemp()
    try:
        monkeypatch.setattr("sys.argv", ["serve.py", "--stream", tmp, *extra_args])
        serve.main()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return seen.get("host"), seen.get("port"), capsys.readouterr().out


def test_by_default_it_listens_on_this_pc_only(monkeypatch, capsys):
    # No port open to the network without an explicit act of the person (public-surface p. 2).
    host, port, out = _run_main(monkeypatch, capsys, [])
    assert host == "127.0.0.1"
    assert port == 8080
    assert "0.0.0.0" not in out
    assert "--lan" in out  # tells the person how to share it when they want to


def test_lan_is_an_explicit_switch_that_warns_and_prints_the_real_address(monkeypatch, capsys):
    host, _, out = _run_main(monkeypatch, capsys, ["--lan"], lan_addrs=("192.168.1.23",))
    assert host == "0.0.0.0"
    assert "http://192.168.1.23:8080/" in out  # an address a phone can open
    assert "http://0.0.0.0" not in out
    assert "WARNING" in out and "local network" in out


def test_lan_addresses_never_lists_loopback_or_the_wildcard():
    serve = _load_serve()
    for addr in serve.lan_addresses():
        assert not addr.startswith("127.")
        assert addr != "0.0.0.0"


def _same_origin_source_js():
    with open(os.path.join(WEB, "index.html"), encoding="utf-8") as fh:
        page = fh.read()
    m = re.search(r"function sameOriginSource\(raw, here\) \{.*?\n  \}\n", page, re.S)
    assert m, "index.html must check ?src= against its own origin"
    return m.group(0)


def test_the_page_refuses_a_playlist_from_another_host():
    fn = _same_origin_source_js()
    assert "origin" in fn
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed: the behaviour of sameOriginSource needs a JS engine")
    here = "http://192.168.1.23:8080/?src=x"
    cases = [None, "/stream/other.m3u8", "stream/a.m3u8", "http://192.168.1.23:8080/stream/b.m3u8",
             "http://evil.example/x.m3u8", "//evil.example/x.m3u8", "https://192.168.1.23:8080/x.m3u8",
             "http://192.168.1.23:8081/x.m3u8", "javascript:alert(1)", "data:application/x-mpegurl,#EXTM3U"]
    script = fn + "\nconsole.log(JSON.stringify(%s.map(function (c) { return sameOriginSource(c, %s); })));" % (
        json.dumps(cases), json.dumps(here))
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    got = json.loads(res.stdout)
    assert got[:4] == ["/stream/live.m3u8", "/stream/other.m3u8", "/stream/a.m3u8", "/stream/b.m3u8"]
    assert got[4:] == [None] * 6


def _get_host(port, path, host):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.putrequest("GET", path, skip_host=True)
    conn.putheader("Host", host)
    conn.endheaders()
    resp = conn.getresponse()
    resp.read()
    status = resp.status
    conn.close()
    return status


def test_a_foreign_host_header_is_refused_dns_rebinding(viewer_server):
    port = viewer_server
    for path in ("/", "/stream/live.m3u8"):
        for host in ("evil.example:%d" % port, "evil.example", "192.168.1.23:%d" % port,
                     "127.0.0.1:%d" % (port + 1), "127.0.0.1.evil.example:%d" % port):
            assert _get_host(port, path, host) == 403, (path, host)
        for host in ("127.0.0.1:%d" % port, "localhost:%d" % port, "[::1]:%d" % port):
            assert _get_host(port, path, host) == 200, (path, host)


def test_lan_mode_also_accepts_this_pcs_printed_address():
    serve = _load_serve()
    assert "192.168.1.23:8080" not in serve.allowed_hosts(8080, False, ["192.168.1.23"])
    assert "192.168.1.23:8080" in serve.allowed_hosts(8080, True, ["192.168.1.23"])
    assert "evil.example:8080" not in serve.allowed_hosts(8080, True, ["192.168.1.23"])


def test_index_html_is_revalidated_not_cached_for_an_hour(viewer_server):
    cc = _get(viewer_server, "/")[3].get("cache-control")
    assert cc == "no-cache", cc
    assert _get(viewer_server, "/stream/segment0.ts")[3].get("cache-control") == "public, max-age=3600"

