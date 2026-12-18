# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lane 181-n3 / B-063: the DJI Goggles N3 PC-screen path, as the user-confirmed
OpenN3Display project does it (nitinbngowda/OpenN3Display, GPL-3.0-or-later,
commit 38f6c0d / v0.4.2; https://github.com/nitinbngowda/OpenN3Display).

What OpenN3Display does, and what this module does the same way, in the same
order, with the same settings:

  1. push a small standalone receiver `n3_video0_rx` to `/data/local/tmp/odji/`
     (chmod 755, SHA-256 verified). It writes NOTHING to /vendor, /system or
     /cache and nothing starts it at boot: a power-cycle is stock.
  2. stop the DJI screen (`setprop dji.glasses_service 0`, wait for it to stop).
  3. launch the receiver: `n3_video0_rx --port 5572 --width W --height H
     --nframes 8 --max-queued 3`. It listens on TCP 5572.
  4. stream the PC screen to it: FFmpeg captures the desktop and encodes H.264
     Annex-B; each access unit is sent as `[u32 LE length][AU]` over TCP 5572,
     with OpenN3Display's exact low-latency encoder settings.
  5. on stop: SIGKILL the receiver, bring the DJI screen back
     (`setprop dji.glasses_service 1`), and remove the receiver + its log.

The only difference from OpenN3Display is HOW the root commands in steps 1-3 and
5 are issued. OpenN3Display runs them over `adb shell` after a session-ADB USB
switch. This branch must never change the USB composition (bug B-063: the gadget
teardown/rebuild under the one DJI VID/PID blue-screened Windows), so the same
commands go over the root command channel `n3_adb` already opened on
192.168.60.2:4444 over the STOCK RNDIS composition. The video stream to
192.168.60.2:5572 runs over that same stock RNDIS link, exactly as OpenN3Display
streams over stock RNDIS (round-2 research: TCP 5572, no `sys.usb.config` change).

Ported from OpenN3Display src/openn3display/streamer.py (same license): AUD,
analyze_au, split_aus, build_ffmpeg_cmd and the AU framing in stream().
Co-authored-by: nitinbngowda <noreply@github.com>
"""
import hashlib
import os
import socket
import struct
import subprocess
import sys
import time

import n3_adb


# OpenN3Display defaults (src/openn3display/config.py): the stock RNDIS address of
# the N3, the video port, and the 1080p60 / 12 Mbit low-latency profile users ran.
RX_HOST = n3_adb.SHELL_HOST           # 192.168.60.2 (the goggles over stock RNDIS)
VIDEO_PORT = 5572
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
DEFAULT_FPS = 60
DEFAULT_BITRATE = '12M'
DEFAULT_BUFSIZE = '3M'
DEFAULT_GOP = 120
NFRAMES = 8
MAX_QUEUED = 3

# Where OpenN3Display keeps the receiver: a flat file in the app's scratch dir, not
# /vendor, not started at boot. Matches n3_adb.TMP's parent scheme (/data/local/tmp).
DEVICE_SCRATCH = '/data/local/tmp/odji'
DEVICE_RX = DEVICE_SCRATCH + '/n3_video0_rx'
DEVICE_LOG = DEVICE_SCRATCH + '/v0.log'

LISTEN_TIMEOUT_S = 15.0


def say(text):
    print(text, flush=True)


def receiver_binary():
    """The bundled OpenN3Display receiver (goggles-mods/dist-n3-video0/n3_video0_rx)."""
    import deploy_goggles3 as deploy
    return deploy.DIST_N3_VIDEO0 / 'n3_video0_rx'


# --- H.264 Annex-B access-unit framing ---------------------------------------
# Ported verbatim (behaviour and constants) from OpenN3Display streamer.py, so the
# bytes on the wire are exactly what n3_video0_rx expects: AUD-delimited access
# units, each prefixed with a 32-bit little-endian length. GPL-3.0-or-later.

AUD = b"\x00\x00\x00\x01\x09"
MAX_PENDING_BUF_BYTES = 4 * 1024 * 1024


def analyze_au(au):
    """(primary_nal_type, is_idr) by scanning Annex-B start codes. OpenN3Display."""
    first_non_aud = -1
    is_idr = 0
    i = 0
    n = len(au)
    while i + 3 < n:
        if i + 4 < n and au[i:i + 4] == b"\x00\x00\x00\x01":
            t = au[i + 4] & 0x1F
            i += 4
        elif au[i:i + 3] == b"\x00\x00\x01":
            t = au[i + 3] & 0x1F
            i += 3
        else:
            i += 1
            continue
        if t == 5:
            is_idr = 1
        if first_non_aud == -1 and t not in (9, 6):
            first_non_aud = t
        if 1 <= t <= 5:
            return (5 if is_idr else t), is_idr
    return first_non_aud, is_idr


def split_aus(buf, flush=False):
    """Extract complete AUD-delimited access units in place from `buf`. OpenN3Display."""
    aus = []
    p0 = buf.find(AUD)
    if p0 < 0:
        if flush:
            buf.clear()
        elif len(buf) > len(AUD) - 1:
            del buf[:-(len(AUD) - 1)]
        return aus
    while True:
        p1 = buf.find(AUD, p0 + 5)
        if p1 < 0:
            break
        aus.append(bytes(buf[p0:p1]))
        p0 = p1
    if flush:
        if len(buf) > p0 + 5:
            aus.append(bytes(buf[p0:]))
        buf.clear()
    elif p0 > 0:
        del buf[:p0]
    if not flush and len(buf) > MAX_PENDING_BUF_BYTES:
        del buf[:-(len(AUD) - 1)]
    return aus


def frame_au(au):
    """One access unit on the wire: [u32 LE length][Annex-B AU]. OpenN3Display."""
    return struct.pack("<I", len(au)) + au


def build_ffmpeg_cmd(ffmpeg, encoder='d3d11-nvenc', width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT,
                     fps=DEFAULT_FPS, bitrate=DEFAULT_BITRATE, bufsize=DEFAULT_BUFSIZE,
                     gop=DEFAULT_GOP, output_idx=0):
    """OpenN3Display's low-latency FFmpeg command line (streamer.build_ffmpeg_cmd),
    verbatim settings. Captures the desktop and writes H.264 Annex-B to stdout; the
    stream loop frames it. GPL-3.0-or-later."""
    common_in = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
                 "-fflags", "+nobuffer+flush_packets", "-flags", "low_delay",
                 "-max_delay", "0"]
    nvenc_args = ["-c:v", "h264_nvenc", "-preset", "p1", "-tune", "ull", "-zerolatency", "1",
                  "-delay", "0", "-bf", "0", "-rc", "cbr", "-b:v", bitrate, "-maxrate", bitrate,
                  "-bufsize", bufsize, "-g", str(gop), "-aud", "1"]
    qsv_args = ["-c:v", "h264_qsv", "-preset", "veryfast", "-async_depth", "1", "-bf", "0",
                "-low_delay_brc", "1", "-look_ahead", "0", "-b:v", bitrate, "-maxrate", bitrate,
                "-bufsize", bufsize, "-g", str(gop), "-aud", "1"]
    amf_args = ["-c:v", "h264_amf", "-usage", "ultralowlatency", "-quality", "speed", "-rc", "cbr",
                "-b:v", bitrate, "-maxrate", bitrate, "-bufsize", bufsize, "-g", str(gop), "-aud", "1"]
    common_out = ["-an", "-fps_mode", "vfr", "-flush_packets", "1", "-f", "h264", "pipe:1"]
    grab = "ddagrab=output_idx=%d:framerate=%d:draw_mouse=1:dup_frames=1" % (output_idx, fps)
    if encoder == "d3d11-nvenc":
        return [*common_in, "-f", "lavfi", "-i",
                "%s,hwdownload,format=bgra" % grab,
                "-vf", "hwupload_cuda,scale_cuda=%d:%d:format=nv12" % (width, height),
                *nvenc_args, *common_out]
    if encoder == "nvenc-cpu":
        return [*common_in, "-f", "lavfi", "-i",
                "%s,hwdownload,format=bgra,scale=%d:%d" % (grab, width, height),
                "-pix_fmt", "yuv420p", *nvenc_args, *common_out]
    if encoder == "qsv-zc":
        return [*common_in, "-f", "lavfi", "-i",
                ("%s,hwmap=derive_device=qsv:extra_hw_frames=16,"
                 "vpp_qsv=w=%d:h=%d:format=nv12" % (grab, width, height)),
                *qsv_args, *common_out]
    if encoder == "amf-d3d11":
        return [*common_in, "-f", "lavfi", "-i",
                "%s,hwdownload,format=bgra,scale=%d:%d" % (grab, width, height),
                "-pix_fmt", "nv12", *amf_args, *common_out]
    raise ValueError("unsupported encoder %r" % encoder)


# --- device steps over the stock-RNDIS root command channel -------------------
# OpenN3Display issues these over `adb shell`; here they go over n3_adb.one_shot
# (TCP 192.168.60.2:4444), so the USB composition is never changed (bug B-063).

def push_receiver(one_shot, log=say):
    """Push n3_video0_rx to /data/local/tmp/odji and verify its SHA-256, like
    OpenN3Display sync_video0_binary, but over the command channel (base64, no adb
    push). Returns True on success. Nothing is written outside /data."""
    src = receiver_binary()
    if not src.is_file():
        log('[n3] the receiver binary is missing from the bundle: %s' % src)
        return False
    data = src.read_bytes()
    want = hashlib.sha256(data).hexdigest()
    # Already on the goggles with the right bytes? Then do not push again (OpenN3Display skip check).
    cur = one_shot('sha256sum %s 2>/dev/null | cut -d" " -f1' % DEVICE_RX).strip()
    if cur == want:
        log('[n3] receiver already up to date (%s)' % want[:12])
        return True
    import base64
    b64 = base64.b64encode(data).decode('ascii')
    one_shot('mkdir -p %s; rm -f %s %s.b64' % (DEVICE_SCRATCH, DEVICE_RX, DEVICE_RX))
    chunk = 700
    for i in range(0, len(b64), chunk):
        one_shot("printf '%%s' '%s' >> %s.b64" % (b64[i:i + chunk], DEVICE_RX))
    got = one_shot('base64 -d %s.b64 > %s && chmod 755 %s && sha256sum %s | cut -d" " -f1; rm -f %s.b64'
                   % (DEVICE_RX, DEVICE_RX, DEVICE_RX, DEVICE_RX, DEVICE_RX)).strip().splitlines()
    got = got[-1].strip() if got else ''
    if got != want:
        log('[n3] receiver SHA-256 mismatch: host=%s device=%s' % (want[:12], (got or "?")[:12]))
        return False
    log('[n3] pushed %s (%s)' % (DEVICE_RX, want[:12]))
    return True


def stop_stock_ui(one_shot, log=say, timeout_s=15.0, sleeper=time.sleep):
    """Stop the DJI screen before the receiver takes the display (OpenN3Display
    stop_stock_ui): setprop dji.glasses_service 0, then wait for init to report it
    stopped. Returns True once stopped."""
    one_shot('setprop dji.glasses_service 0')
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        st = one_shot('getprop init.svc.dji_glasses').strip()
        if 'stopped' in st:
            log('[n3] DJI screen stopped')
            return True
        sleeper(0.25)
    log('[n3] the DJI screen did not stop in %ds' % int(timeout_s))
    return False


def launch_receiver(one_shot, log=say, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT, hud=False):
    """Start n3_video0_rx detached, exactly as OpenN3Display launches it."""
    cmd = ('nohup %s --port %d --width %d --height %d --nframes %d --max-queued %d%s > %s 2>&1 </dev/null &'
           % (DEVICE_RX, VIDEO_PORT, width, height, NFRAMES, MAX_QUEUED,
              ' --hud' if hud else '', DEVICE_LOG))
    log('[n3] launching the receiver (zero /vendor writes): %s' % DEVICE_RX)
    one_shot(cmd)


def wait_listen(one_shot, log=say, timeout_s=None, sleeper=time.sleep):
    """Wait until the receiver is listening on TCP 5572 (OpenN3Display port-LISTEN poll)."""
    if timeout_s is None:
        timeout_s = LISTEN_TIMEOUT_S
    port_hex = '%04X' % VIDEO_PORT
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        hit = one_shot('grep -i ":%s .* 0A " /proc/net/tcp /proc/net/tcp6 2>/dev/null' % port_hex)
        if hit.strip():
            log('[n3] the receiver is listening on %s:%d' % (RX_HOST, VIDEO_PORT))
            return True
        alive = one_shot('pgrep -x n3_video0_rx 2>/dev/null').strip()
        if not alive:
            tail = one_shot('tail -n 20 %s 2>&1' % DEVICE_LOG).strip()
            log('[n3] the receiver exited before it listened: %s' % (tail or 'no log'))
            return False
        sleeper(0.3)
    log('[n3] the receiver did not listen on %d in %ds' % (VIDEO_PORT, int(timeout_s)))
    return False


def restore_stock_ui(one_shot, log=say):
    """Bring the DJI screen back and leave nothing behind: SIGKILL the receiver,
    setprop dji.glasses_service 1, remove the receiver + its log. n3_video0_rx also
    restores the screen itself when the PC link drops; this is the belt-and-braces
    stop. Returns True when init reports the screen running again."""
    one_shot('pkill -9 -x n3_video0_rx 2>/dev/null; setprop dji.glasses_service 1; '
             'rm -f %s %s' % (DEVICE_RX, DEVICE_LOG))
    st = one_shot('sleep 1; getprop init.svc.dji_glasses').strip()
    if 'running' in st:
        log('[n3] the DJI screen is back')
        return True
    log('[n3] the DJI screen did not come back on its own: switch the goggles off and on.')
    return False


def stream(ffmpeg, encoder='d3d11-nvenc', host=RX_HOST, port=VIDEO_PORT,
           width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT, fps=DEFAULT_FPS,
           bitrate=DEFAULT_BITRATE, bufsize=DEFAULT_BUFSIZE, gop=DEFAULT_GOP,
           connector=None, log=say, _stop=None):
    """FFmpeg -> Annex-B AU framing -> TCP [u32 LE len][AU], OpenN3Display's loop.

    Opens the socket to the goggles' RNDIS address first, then runs FFmpeg and
    forwards each access unit. Returns the frame count. `connector`/`_stop` are
    injectable for tests."""
    import threading
    stop = _stop or threading.Event()
    cmd = build_ffmpeg_cmd(ffmpeg, encoder, width, height, fps, bitrate, bufsize, gop)
    open_it = connector or (lambda a: socket.create_connection(a, timeout=6))
    log('[n3] PC screen -> %s:%d  %dx%d@%dfps  %s (OpenN3Display path)' %
        (host, port, width, height, fps, bitrate))
    sock = open_it((host, port))
    try:
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    except OSError:
        pass
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            bufsize=0, creationflags=flags)
    buf = bytearray()
    frames = 0
    fd = proc.stdout.fileno()
    try:
        while not stop.is_set():
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                for au in split_aus(buf, flush=True):
                    sock.sendall(frame_au(au))
                    frames += 1
                break
            buf.extend(chunk)
            for au in split_aus(buf):
                if stop.is_set():
                    break
                sock.sendall(frame_au(au))
                frames += 1
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.kill()
        try:
            proc.stdout.close()
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass
    log('[n3] stream ended after %d frames' % frames)
    return frames


def run(log=say, connector=None, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT,
        one_shot=None, ffmpeg=None, _stop=None):
    """Do OpenN3Display's PC-screen path over the already-open stock-RNDIS root
    command channel: push the receiver, stop the DJI screen, launch the receiver,
    stream, and on any exit bring the DJI screen back and remove the receiver.

    `one_shot`, `connector`, `ffmpeg` are injectable for tests; by default device
    commands go over n3_adb.one_shot (192.168.60.2:4444) and video over TCP 5572."""
    shot = one_shot or (lambda c: n3_adb.one_shot(c, connector=connector))
    if ffmpeg is None:
        import bridge_goggles2
        ffmpeg = bridge_goggles2.find_ffmpeg()
        if not ffmpeg:
            log('[n3] ffmpeg was not found; set SHRAMKO_FFMPEG. Nothing was sent to the goggles.')
            return 1
    if not push_receiver(shot, log=log):
        return 1
    if not stop_stock_ui(shot, log=log):
        restore_stock_ui(shot, log=log)
        return 1
    launch_receiver(shot, log=log, width=width, height=height)
    if not wait_listen(shot, log=log):
        restore_stock_ui(shot, log=log)
        return 1
    log('[n3] the PC screen goes to the N3 over the stock USB link. Ctrl+C to stop; the DJI '
        'screen comes back and the receiver is removed when it stops.')
    try:
        stream(ffmpeg, host=RX_HOST, width=width, height=height, log=log,
               connector=connector, _stop=_stop)
        return 0
    except OSError as exc:
        log('[n3] the stream stopped: %s' % exc)
        return 1
    finally:
        restore_stock_ui(shot, log=log)
