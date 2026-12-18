"""Goggles -> Mac: gl_receive.py against pretend goggles behind a fake USB link (what usbnet.open_usb_udp_socket
gives on a Mac). The units reach the app framed and unchanged, the status lines carry the measured numbers, a slow
app never holds up the receiver, recording is a copy, and a running sender blocks receiving. No USB, no goggles."""
import io
import json
import socket
import struct
import sys
import tempfile
import threading
import time
import types
import unittest
from collections import deque
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(REPO))

import gl_events  # noqa: E402
import gl_receive  # noqa: E402
from gui.recv import h264  # noqa: E402
from gui.recv.live_protocol import LiveProtocol  # noqa: E402
from gui.recv.source import UdpLiveSource  # noqa: E402

PART = 1200
START = b'\x00\x00\x00\x01'


def _emulation_prevented(raw):
    out, zeros = bytearray(), 0
    for b in raw:
        if zeros >= 2 and b <= 3:
            out.append(3)
            zeros = 0
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)


def sps_1920x1080():
    """A baseline SPS of a 1920x1080 picture (120 x 68 macroblocks, 8 rows cropped)."""
    bits = []

    def u(n, v):
        bits.extend((v >> (n - 1 - i)) & 1 for i in range(n))

    def ue(v):
        v += 1
        u(2 * v.bit_length() - 1, v)

    u(8, 66), u(8, 0), u(8, 40)
    ue(0), ue(0), ue(2), ue(1), u(1, 0)
    ue(119), ue(67)
    u(1, 1), u(1, 1), u(1, 1)
    ue(0), ue(0), ue(0), ue(4)
    u(1, 0), u(1, 1)
    while len(bits) % 8:
        bits.append(0)
    raw = bytes(int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8))
    return START + b'\x67' + _emulation_prevented(raw)


def payload(n, size):
    return bytes((n * 7 + i) % 200 + 20 for i in range(size))


def make_units(count=75, key_every=10):
    """A key unit (SPS, PPS, IDR) every `key_every` units, P pictures between; several datagrams each."""
    units = []
    for n in range(count):
        if n % key_every == 0:
            units.append(sps_1920x1080() + START + b'\x68\xce\x38\x80' + START + b'\x65\x88' + payload(n, 3000))
        else:
            units.append(START + b'\x41\x9a' + payload(n, 1500))
    return units


def packets(session, base, unit):
    chunks = [unit[i:i + PART] for i in range(0, len(unit), PART)]
    out = []
    for part, chunk in enumerate(chunks):
        b = bytearray(bytes(20) + chunk)
        struct.pack_into('<HHH', b, 0, len(b) | 0x8000, session, (base + part * 8) & 0xffff)
        b[6] = 2
        b[7] = LiveProtocol.header_xor(b)
        b[17] = len(chunks) | ((part & 1) << 7)
        b[18] = (part >> 1) & 0xff
        b[19] = part >> 9
        out.append(bytes(b))
    return out


class FakeLink:
    """The socket-like USB link with pretend goggles behind it: after the stream request they confirm and send
    `units` at `fps`, each cut into LiveView datagrams, and count the acknowledgements."""

    def __init__(self, units, fps=50.0):
        self.units, self.fps = list(units), fps
        self.requests, self.acks = [], 0
        self.connected = self.timeout = None
        self.closed = False
        self._queue = deque()
        self._session = self._due = None
        self._next = 0

    def connect(self, address):
        self.connected = address

    def settimeout(self, value):
        self.timeout = value

    def send(self, data):
        if len(data) == 48:
            self.requests.append(bytes(data))
            if self._session is None:
                self._session = struct.unpack_from('<H', data, 2)[0]
                confirm = bytearray(8)
                struct.pack_into('<HH', confirm, 0, 8 | 0x8000, self._session)
                confirm[7] = LiveProtocol.header_xor(confirm)
                self._queue.append(bytes(confirm))
                self._due = time.monotonic()
        elif len(data) == 30 and data[6] == 4:
            self.acks += 1
        return len(data)

    def recv(self, size):
        if not self._queue and self._due is not None and self._next < len(self.units):
            wait = self._due - time.monotonic()
            if wait > 0:
                time.sleep(min(wait, self.timeout or 0.25))
            if time.monotonic() >= self._due:
                self._queue.extend(packets(self._session, self._next * 256, self.units[self._next]))
                self._next += 1
                self._due += 1.0 / self.fps
        if self._queue:
            return self._queue.popleft()
        time.sleep(0.01)
        raise socket.timeout('timed out')

    def close(self):
        self.closed = True


class Output(io.RawIOBase):
    """The app's end of stdout: keeps every byte."""

    def __init__(self):
        self.data = bytearray()
        self.lock = threading.Lock()

    def writable(self):
        return True

    def write(self, b):
        with self.lock:
            self.data += b
        return len(b)


def frames(data):
    """The units in the framed stdout bytes."""
    out, at = [], 0
    while at + 4 <= len(data):
        (n,) = struct.unpack_from('>I', data, at)
        out.append(bytes(data[at + 4:at + 4 + n]))
        at += 4 + n
    assert at == len(data), 'a unit was cut off'
    return out


def events_of(stream, kind):
    lines = [json.loads(line) for line in stream.getvalue().splitlines()]
    return [e for e in lines if e['event'] == kind]


class Run:
    """gl_receive.run in a thread against a FakeLink; stop() asks it to end like SIGINT would."""

    def __init__(self, units, folder, record=False, ffmpeg=None):
        self.link = FakeLink(units)
        self.out, self.err = Output(), io.StringIO()
        self.events = gl_events.Emitter(stream=self.err)
        self.controls = gl_receive.Controls()
        if record:
            self.controls.record(True)
        self.args = gl_receive.parse_cli(['--folder', str(folder)])
        self.source = UdpLiveSource(platform='darwin', usb_opener=lambda port: self.link)
        self.code = None
        self._patch = mock.patch('gui.recv.source.link_address', return_value=None)
        self._patch.start()
        self.thread = threading.Thread(target=self._run, args=(ffmpeg,), daemon=True)
        self.thread.start()

    def _run(self, ffmpeg):
        self.code = gl_receive.run(self.args, self.out, self.events, self.source, ffmpeg, self.controls,
                                   tick_s=0.1, stop_wait_s=20)

    def wait_until_sent(self, timeout=15):
        end = time.monotonic() + timeout
        while self.link._next < len(self.link.units) and time.monotonic() < end:
            time.sleep(0.05)
        time.sleep(0.3)

    def stop(self):
        self.controls.request_stop()
        self.thread.join(30)
        self._patch.stop()
        assert not self.thread.is_alive()


class Receiving(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_units_reach_the_app_framed_and_unchanged(self):
        units = make_units()
        run = Run(units, self.tmp.name)
        run.wait_until_sent()
        run.stop()
        self.assertEqual(run.code, gl_receive.EXIT_OK)
        self.assertEqual(frames(run.out.data), units)            # every unit, in order, byte for byte
        self.assertEqual(run.link.connected, ('192.168.60.2', 9003))
        self.assertTrue(run.link.requests)                       # the stream request went to the goggles
        self.assertEqual(run.link.acks, len(units))              # one acknowledgement per unit
        self.assertTrue(run.link.closed)
        final = events_of(run.err, 'receive')[-1]
        self.assertEqual(final['phase'], 'idle')

    def test_status_lines_show_the_measured_size_fps_and_mbps(self):
        run = Run(make_units(), self.tmp.name)
        run.wait_until_sent()
        run.stop()
        live = [e for e in events_of(run.err, 'receive') if e['phase'] == 'live' and e['fps']]
        self.assertTrue(live, 'no live status line with a rate')
        last = live[-1]
        self.assertEqual((last['width'], last['height']), (1920, 1080))
        self.assertGreater(last['fps'], 30)
        self.assertLess(last['fps'], 70)
        self.assertGreater(last['mbps'], 0.3)
        self.assertEqual(last['via'], 'usb')
        self.assertEqual(last['message'], 'live')
        self.assertFalse(last['recording'])

    def test_recording_is_a_copy_of_the_stream(self):
        units = make_units()
        run = Run(units, self.tmp.name, record=True, ffmpeg=None)
        run.wait_until_sent()
        run.stop()
        final = events_of(run.err, 'receive')[-1]
        self.assertEqual(final['message'], 'saved')
        path = Path(final['record_file'])
        self.assertEqual(path.parent, Path(self.tmp.name))
        self.assertEqual(path.suffix, '.h264')                   # no ffmpeg: the raw stream stays, never re-encoded
        data = path.read_bytes()
        self.assertTrue(h264.has_sps(data[:200]))                # starts where a player can start
        self.assertIn(data, b''.join(units))                     # the same bytes the goggles sent
        self.assertGreater(len(data), len(b''.join(units)) // 2)


class SlowApp(unittest.TestCase):
    def test_a_slow_app_never_holds_up_the_receiver(self):
        key, p = make_units(2, key_every=2)[0], make_units(2)[1]
        pipe = gl_receive.UnitPipe(io.BytesIO(), depth=2, start=False)    # nobody reads
        t0 = time.monotonic()
        results = [pipe.put(u) for u in (key, p, p, p, key, p)]
        self.assertLess(time.monotonic() - t0, 0.5)              # put never waits
        # full after two: the third is dropped, the next P waits for an SPS, the key unit would fit again only when
        # there is room, so it is dropped too and resync goes on
        self.assertEqual(results, [True, True, False, False, False, False])
        self.assertEqual(pipe.dropped, 4)
        pipe._queue.get_nowait()
        pipe._queue.get_nowait()
        self.assertFalse(pipe.put(p))                            # still waiting for a key unit after the loss
        self.assertTrue(pipe.put(key))
        self.assertTrue(pipe.put(p))


class Setup(unittest.TestCase):
    def test_without_the_core_it_says_where_it_looked(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(OSError) as raised:
                gl_receive.add_core_to_path(tmp)
        self.assertIn('recv', str(raised.exception))

    def test_a_running_sender_blocks_receiving(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(gl_receive.gl_backend, 'prime_libusb'), \
                mock.patch.object(gl_receive, 'take_guard', return_value=None), \
                mock.patch.object(gl_receive, 'run') as run:
            code = gl_receive.main(['--folder', tmp], events=gl_events.Emitter(stream=err))
        self.assertEqual(code, gl_receive.EXIT_BUSY)
        run.assert_not_called()
        last = events_of(err, 'receive')[-1]
        self.assertEqual((last['phase'], last['message']), ('error', 'busy'))
        self.assertEqual(events_of(err, 'exit')[-1]['code'], gl_receive.EXIT_BUSY)

    def test_the_guard_is_the_senders_guard(self):
        module = types.SimpleNamespace(acquire=mock.Mock(return_value='held'))
        self.assertEqual(gl_receive.take_guard(module, print), 'held')
        module.acquire.assert_called_once_with(log=print)

    def test_command_line(self):
        args = gl_receive.parse_cli([])
        self.assertTrue(args.folder.replace('\\', '/').endswith('Movies/Goggles Link'))
        self.assertFalse(args.record)
        args = gl_receive.parse_cli(['--watch-parent', '--record', '--folder', '/x'])
        self.assertEqual((args.watch_parent, args.record, args.folder), (True, True, '/x'))


if __name__ == '__main__':
    unittest.main()
