#!/usr/bin/env python3
"""Goggles -> Mac: the helper behind the app's "Goggles -> Mac" tab. Receives the DJI Goggles 3 live view over USB.

    gl_receive.py [--watch-parent] [--folder PATH] [--record]

The goggles must be on *OTG Wired Connection* with *LiveView sharing*. macOS has no RNDIS driver, so the core's
gui/recv/source.UdpLiveSource speaks RNDIS itself over libusb (gui/recv/usbnet.py) and runs the LiveView protocol
(gui/recv/live_protocol.py): the stream request and one acknowledgement per video unit are all that go to the goggles.
gui/recv/session.ReceiveSession runs it (phases, re-request after a stall, measured size / fps / Mbit/s, recording).

stdout  the picture, copied: for each video unit of the goggles a 4-byte big-endian length, then the unit's H.264
        Annex-B bytes exactly as they came. Nothing is decoded or re-encoded here. A length in front of each unit
        (instead of one raw Annex-B stream) lets the app hand each unit to the decoder the moment it is whole,
        instead of waiting for the next start code.
stderr  JSON lines in the gl_events format: `receive` (phase, size, fps, Mbit/s, recording, file), `log`, `exit`.

The receiving thread never waits for the app: units go to stdout through a short queue; when it is full a unit is
dropped (counted as `pipe_dropped`) and the next ones wait for a unit with an SPS, where a decoder can start again.

Recording: the raw .h264 is written while it arrives and put into an .mp4 by copy (ffmpeg -c copy) when it ends
(gui/recv/record.py). SIGUSR1 starts recording, SIGUSR2 ends it. SIGINT / SIGTERM / the end of stdin with
--watch-parent stop (a recording is finished first).

Paths come from the environment, like gl_backend.py: GL_UPSTREAM (the core; default this repository), GL_PYDEPS,
GL_LIBUSB, SHRAMKO_FFMPEG.

Exit codes: 0 ok, 1 problem (the last `receive` line has phase 'error' and the reason), 3 Goggles Link already runs
on this Mac (sending to the goggles and receiving from them never run at the same time).

Part of Goggles Link for Mac (AGPL-3.0-or-later), built on Shramko Goggles Link.
"""
import argparse
import os
import queue
import shutil
import signal
import struct
import sys
import threading
import time
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gl_backend  # noqa: E402
import gl_events  # noqa: E402

EXIT_OK, EXIT_PROBLEM, EXIT_BUSY = 0, 1, 3

#: Units waiting for the app. Small on purpose: a slow reader loses units, never adds delay.
PIPE_DEPTH = 8

#: How often a `receive` status line is written.
TICK_S = 0.5

#: Longest wait for the receiving thread (and a recording's remux by copy) at the end.
STOP_WAIT_S = 120.0

BUSY_TEXT = ('Goggles Link already runs on this Mac (sending to the goggles or receiving from them). '
             'Stop it first: both at once would fight over the goggles.')


def default_folder():
    return str(Path.home() / 'Movies' / 'Goggles Link')


def find_ffmpeg(env=None, which=shutil.which):
    """The ffmpeg for the remux by copy: the app's (SHRAMKO_FFMPEG), else one on PATH, else None (raw .h264)."""
    env = os.environ if env is None else env
    path = env.get('SHRAMKO_FFMPEG')
    if path and os.path.isfile(path):
        return path
    return which('ffmpeg')


def add_core_to_path(root):
    """The core's gui/recv package (and orchestrator/ for the one-copy guard) importable from `root`."""
    root = Path(root)
    if not (root / 'gui' / 'recv' / 'source.py').is_file():
        raise OSError('the receiving part of the core is not there: %s' % (root / 'gui' / 'recv'))
    for folder in (root, root / 'orchestrator'):
        if folder.is_dir() and str(folder) not in sys.path:
            sys.path.insert(0, str(folder))


def take_guard(guard_module, log):
    """The same one-copy guard the sending helper takes: None while the sender (or another receiver) runs."""
    return guard_module.acquire(log=log)


class UnitPipe:
    """Writes units to the app as length + bytes, in a thread of its own; `put` never blocks."""

    def __init__(self, stream, depth=PIPE_DEPTH, start=True):
        self._stream = stream
        self._queue = queue.Queue(depth)
        self.sent = self.dropped = 0
        self.closed = False
        self._resync = False
        self._thread = threading.Thread(target=self._write_loop, name='unit-pipe', daemon=True)
        if start:
            self._thread.start()

    def put(self, unit):
        """Queue one unit for the app. False when it was dropped (queue full, or waiting for an SPS after a drop)."""
        if self.closed:
            return False
        from gui.recv import h264
        if self._resync:
            if not h264.has_sps(unit):
                self.dropped += 1
                return False
            self._resync = False
        try:
            self._queue.put_nowait(bytes(unit))
        except queue.Full:
            self.dropped += 1
            self._resync = True
            return False
        return True

    def _write_loop(self):
        while True:
            unit = self._queue.get()
            if unit is None:
                return
            try:
                self._stream.write(struct.pack('>I', len(unit)) + unit)
                self._stream.flush()
            except (OSError, ValueError):       # the app closed its end
                self.closed = True
                return
            self.sent += 1

    def close(self, wait=2.0):
        if not self._thread.is_alive():
            self.closed = True
            return
        try:
            self._queue.put(None, timeout=wait)
        except queue.Full:
            pass
        self._thread.join(wait)
        self.closed = True


def tee_source(inner, pipe):
    """A Source that hands every unit `inner` reads to the pipe as well (gui/recv/source.Source interface)."""
    from gui.recv.source import Source

    class TeeSource(Source):
        name = inner.name

        @property
        def dropped(self):
            return inner.dropped

        def ready(self):
            return inner.ready()

        def open(self):
            inner.open()

        def read(self):
            unit = inner.read()
            if unit is not None:
                pipe.put(unit)
            return unit

        def restart(self):
            inner.restart()

        def close(self):
            inner.close()

    return TeeSource()


class NoPreview:
    """ReceiveSession's preview slot: the app decodes the units itself (VideoToolbox), so ffmpeg is only the remux."""

    failed = ''

    def write(self, unit):
        pass

    def close(self):
        pass


class Controls:
    """What the signals ask for, applied by the main loop (never inside a signal handler)."""

    def __init__(self):
        self.stop = False
        self._records = deque()

    def request_stop(self, *_):
        self.stop = True

    def record(self, on):
        self._records.append(bool(on))

    def take(self):
        out = []
        while self._records:
            out.append(self._records.popleft())
        return out


def status(session, source, pipe):
    """One `receive` line: the session's snapshot in the shape the app reads (GogglesLinkCore/ReceiveStatus.swift)."""
    snap = session.snapshot()
    message = snap['message'].rsplit('_msg_', 1)[-1]
    if message == 'no_ffmpeg':          # the window's "no preview" text; the app decodes by itself
        message = 'live'
    line = {'phase': snap['phase'], 'message': message, 'detail': snap['detail'],
            'recording': snap['recording'], 'record_file': snap['record_file'], 'folder': snap['folder'],
            'via': getattr(source, 'via', ''), 'usb_problem': getattr(source, 'usb_problem', ''),
            'pipe_dropped': pipe.dropped}
    line.update(snap['stats'])
    return line


def run(args, out, events, source, ffmpeg, controls, sleep=time.sleep, tick_s=TICK_S, stop_wait_s=STOP_WAIT_S):
    """Receive until `controls.stop` (or the session ends by itself). -> exit code."""
    from gui.recv.session import ReceiveSession
    pipe = UnitPipe(out)
    session = ReceiveSession(tee_source(source, pipe), ffmpeg=ffmpeg, folder=args.folder, record=args.record,
                             net=lambda: getattr(source, 'net', None) or 'no_adapter',
                             make_preview=lambda _ffmpeg, _hub: NoPreview())
    session.start()
    try:
        while not controls.stop and session.running():
            for on in controls.take():
                ok, _message, detail = session.set_record(on)
                if not ok:
                    events.warn('Recording did not start. %s' % detail)
            events.emit('receive', **status(session, source, pipe))
            sleep(tick_s)
    finally:
        session.stop(wait=stop_wait_s)
        pipe.close()
    final = status(session, source, pipe)
    events.emit('receive', **final)
    return EXIT_PROBLEM if final['phase'] == 'error' else EXIT_OK


def parse_cli(argv):
    p = argparse.ArgumentParser(prog='gl_receive', description=__doc__.split('\n')[0])
    p.add_argument('--watch-parent', action='store_true', help='stop when stdin ends (the app is gone)')
    p.add_argument('--folder', default=default_folder(), help='where recordings go')
    p.add_argument('--record', action='store_true', help='record from the start')
    return p.parse_args(argv)


def fail(events, text, code=EXIT_PROBLEM):
    events.emit('receive', phase='error', message='busy' if code == EXIT_BUSY else 'error', detail=text)
    events.emit('exit', code=code)
    return code


def main(argv=None, events=None):
    events = events or gl_events.Emitter(stream=sys.stderr)
    args = parse_cli(sys.argv[1:] if argv is None else argv)
    events.log('Receiver started (pid %d).' % os.getpid())
    try:
        gl_backend.add_pydeps_to_path()
        add_core_to_path(gl_backend.upstream_root())
        gl_backend.prime_libusb(gl_backend.libusb_path())
    except ImportError as e:
        return fail(events, 'the Python package pyusb is missing (%s)' % e)
    except OSError as e:
        return fail(events, str(e))
    import instance_guard
    from gui.recv.source import UdpLiveSource
    guard = take_guard(instance_guard, events.log)
    if guard is None:
        return fail(events, BUSY_TEXT, EXIT_BUSY)
    controls = Controls()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, controls.request_stop)
    signal.signal(signal.SIGUSR1, lambda *_: controls.record(True))
    signal.signal(signal.SIGUSR2, lambda *_: controls.record(False))
    if args.watch_parent:
        gl_backend.watch_parent(gl_backend.parent_pipe(), controls.request_stop)
    try:
        code = run(args, sys.stdout.buffer, events, UdpLiveSource(), find_ffmpeg(), controls)
    except Exception as e:  # noqa: BLE001 - the app must always get a reason, never a silent end
        return fail(events, '%s: %s' % (type(e).__name__, e))
    finally:
        guard.release()
    events.log('Receiver stopped.')
    events.emit('exit', code=code)
    return code


if __name__ == '__main__':
    sys.exit(main())
