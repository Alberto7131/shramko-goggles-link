"""The DJI Goggles N3 PC-screen path must do what the user-confirmed OpenN3Display project does
(orchestrator/n3_video0.py): a small receiver pushed to /data/local/tmp/odji, the DJI screen stopped,
the receiver launched on TCP 5572, and the PC screen streamed as [u32 LE len][Annex-B AU] over the
stock RNDIS link. No goggles, no adb, no network: every device step goes through an injected one_shot
and every socket through an injected connector. Each test pins a behaviour that differs from the old
adb-reverse eyepiece_bridge path (negative control on 58a6b240).
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "orchestrator"))

import n3_video0  # noqa: E402


# --- the wire framing OpenN3Display's receiver expects ------------------------

def test_frame_au_is_u32le_length_prefixed():
    au = b"\x00\x00\x00\x01\x09\x10" + b"payload-bytes"
    framed = n3_video0.frame_au(au)
    assert framed[:4] == struct.pack("<I", len(au))
    assert framed[4:] == au


def test_split_aus_cuts_on_the_aud_start_code():
    a = n3_video0.AUD + b"\x67sps"          # one access unit
    b = n3_video0.AUD + b"\x65idr-slice"     # the next one
    buf = bytearray(a + b)
    out = n3_video0.split_aus(buf)           # non-flush keeps the last (incomplete) AU in buf
    assert out == [a]
    assert bytes(buf) == b
    assert n3_video0.split_aus(buf, flush=True) == [b]


def test_analyze_au_marks_an_idr():
    idr = n3_video0.AUD + b"\x00\x00\x01\x65rest"   # nal_unit_type 5 = IDR
    nal_type, is_idr = n3_video0.analyze_au(idr)
    assert is_idr == 1 and nal_type == 5


# --- OpenN3Display's low-latency encoder settings -----------------------------

def test_build_ffmpeg_cmd_uses_openn3display_low_latency_settings():
    cmd = n3_video0.build_ffmpeg_cmd("ffmpeg", encoder="d3d11-nvenc")
    s = " ".join(cmd)
    assert "h264_nvenc" in s
    assert "-preset p1" in s and "-tune ull" in s and "-zerolatency 1" in s
    assert "-rc cbr" in s and "-b:v 12M" in s and "-g 120" in s and "-aud 1" in s
    assert "ddagrab" in s and "scale_cuda=1920:1080:format=nv12" in s
    assert cmd[-1] == "pipe:1" and "-f" in cmd


# --- the device steps and their order, over the stock-RNDIS command channel ---

class _Recorder:
    """An injected one_shot: records commands, answers getprop/sha256/listen with canned text.

    `verify_sha` is returned for the base64-push verify step (so push_receiver succeeds); the
    initial "is it already there" sha check returns "" so the receiver is always (re)pushed.
    """

    def __init__(self, verify_sha="", dji="running", listening=True):
        self.cmds = []
        self.verify_sha = verify_sha
        self.dji = dji
        self.listening = listening

    def __call__(self, cmd):
        self.cmds.append(cmd)
        if "getprop init.svc.dji_glasses" in cmd:
            # stop_stock_ui (before launch) wants "stopped"; restore (after launch) wants "running".
            launched = any("n3_video0_rx --port" in c for c in self.cmds)
            return self.dji if launched else "stopped"
        if "base64 -d" in cmd and "sha256sum" in cmd:        # the push verify
            return self.verify_sha
        if cmd.startswith("sha256sum") and "cut" in cmd:     # the "already up to date?" check
            return ""
        if "/proc/net/tcp" in cmd:                           # 5572 == 0x15C4, LISTEN probe
            return "  1: 0100007F:15C4 00000000:0000 0A" if self.listening else ""
        if "pgrep -x n3_video0_rx" in cmd:
            return "1234"
        return ""

    def joined(self):
        return "\n".join(self.cmds)


def test_run_pushes_the_receiver_stops_ui_launches_5572_streams_and_restores(monkeypatch, tmp_path):
    # Bundle a stand-in receiver so push_receiver reads real bytes and a real SHA-256.
    import hashlib
    rx = tmp_path / "n3_video0_rx"
    rx.write_bytes(b"ELF-stub-receiver-bytes")
    want = hashlib.sha256(rx.read_bytes()).hexdigest()
    monkeypatch.setattr(n3_video0, "receiver_binary", lambda: rx)

    sockets = []

    class _Sock:
        def __init__(self, addr):
            self.addr = addr
            sockets.append(self)

        def setsockopt(self, *a):
            pass

        def sendall(self, _b):
            pass

        def close(self):
            pass

    frames = {"n": 0}

    def fake_stream(ffmpeg, **kw):
        # record the target the sender connects to, then return a frame count without FFmpeg.
        # run() passes host=RX_HOST and no port, so stream() would use its default VIDEO_PORT (5572).
        kw["connector"]((kw["host"], n3_video0.VIDEO_PORT))
        frames["n"] = 3
        return frames["n"]

    monkeypatch.setattr(n3_video0, "stream", fake_stream)

    shot = _Recorder(verify_sha=want)
    code = n3_video0.run(log=lambda _m: None, one_shot=shot, ffmpeg="ffmpeg",
                         connector=lambda addr: _Sock(addr))
    assert code == 0
    out = shot.joined()
    # 1. receiver pushed to /data/local/tmp/odji and verified; 2. DJI screen stopped
    assert "/data/local/tmp/odji/n3_video0_rx" in out
    assert "setprop dji.glasses_service 0" in out
    # 3. receiver launched on TCP 5572 with OpenN3Display's args
    assert "n3_video0_rx --port 5572" in out and "--nframes 8" in out and "--max-queued 3" in out
    # 4. the sender connected to the goggles' RNDIS address on 5572
    assert sockets and sockets[0].addr == (n3_video0.RX_HOST, 5572) == ("192.168.60.2", 5572)
    # 5. on exit the DJI screen is restored and the receiver removed (nothing left behind)
    assert "setprop dji.glasses_service 1" in out
    assert "pkill -9 -x n3_video0_rx" in out


def test_run_restores_the_screen_when_the_receiver_never_listens(monkeypatch, tmp_path):
    import hashlib
    rx = tmp_path / "n3_video0_rx"
    rx.write_bytes(b"stub")
    want = hashlib.sha256(rx.read_bytes()).hexdigest()
    monkeypatch.setattr(n3_video0, "receiver_binary", lambda: rx)
    # the receiver is pushed and launched but never reaches LISTEN (listening=False); wait_listen
    # gives up after a bounded poll, and run must restore the screen without ever streaming.
    monkeypatch.setattr(n3_video0, "LISTEN_TIMEOUT_S", 0.3)
    monkeypatch.setattr(n3_video0, "stream", lambda *a, **k: (_ for _ in ()).throw(AssertionError("streamed")))
    shot = _Recorder(verify_sha=want, listening=False)
    code = n3_video0.run(log=lambda _m: None, one_shot=shot, ffmpeg="ffmpeg",
                         connector=lambda addr: None, width=1280, height=720)
    assert code == 1
    assert "setprop dji.glasses_service 1" in shot.joined()   # screen restored on the failure path
