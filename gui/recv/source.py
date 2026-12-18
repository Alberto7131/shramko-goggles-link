"""Where a ReceiveSession gets its H.264 Annex-B units from.

Part of Shramko Goggles Link (AGPL-3.0-or-later).

`Source` is the small interface; `UdpLiveSource` is the DJI Goggles 3 liveview over the OTG / RNDIS USB link (the
goggles at 192.168.60.2:9003, this PC on 192.168.60.x). A second source (for example Annex-B over an adb-forwarded
TCP port) only has to implement the same five methods. The link helpers here are also what
tools/goggles-recv/recv.py uses (one implementation).

What goes to the goggles: the 48-byte stream request and the acknowledgement of each video unit. Nothing else.
"""
import socket
import sys
import time

from gui.recv.live_protocol import LiveProtocol

GOGGLES_HOST = '192.168.60.2'
GOGGLES_PORT = 9003
LOCAL_PORT = 12346
PC_ADDRESS = '192.168.60.1'

#: With no video unit for this long the stream counts as stopped and is asked for again.
STALL_SECONDS = 3.0

#: What a UDP socket reports when the goggles are there but nothing listens on the port yet ("Share Liveview
#: to Mobile Device via Wi-Fi" is off, or restarting). Not the end of the session.
NOT_LISTENING = (ConnectionResetError, ConnectionRefusedError)


def link_address(host, port):
    """This PC's address on the goggles' own network, or None when it has none.

    connect() on a UDP socket sends nothing, it only asks the routing table which address would be used. Anything
    outside the goggles' /24 means the packets would leave through Wi-Fi or Ethernet, not through the goggles' cable.
    """
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect((host, port))
        mine, theirs = probe.getsockname()[0], probe.getpeername()[0]
    except OSError:
        return None
    finally:
        probe.close()
    return mine if mine.rsplit('.', 1)[0] == theirs.rsplit('.', 1)[0] else None


def open_socket(address, host, port, local_port):
    """A UDP socket on this PC's own side of the link, that hears only the goggles."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Windows would let a second program share the port and take half of the packets.
        exclusive = getattr(socket, 'SO_EXCLUSIVEADDRUSE', None)
        if exclusive is not None:
            sock.setsockopt(socket.SOL_SOCKET, exclusive, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2 * 1024 * 1024)
        sock.bind((address, local_port))
        sock.connect((host, port))
        sock.settimeout(0.25)
    except OSError:
        sock.close()
        raise
    return sock


class Source:
    """The interface a ReceiveSession reads from. `dropped` counts units that never arrived whole."""

    name = 'source'
    dropped = 0

    def ready(self):
        """True when the link exists and open() may be tried (it sends nothing)."""
        raise NotImplementedError

    def open(self):
        """Open the link; OSError with the reason when it cannot."""
        raise NotImplementedError

    def read(self):
        """One whole Annex-B unit, or None after a short wait (<= 0.25 s). OSError: the link ended."""
        raise NotImplementedError

    def restart(self):
        """The picture stopped: ask for it again, like a fresh start would."""
        raise NotImplementedError

    def close(self):
        raise NotImplementedError


class UdpLiveSource(Source):
    """The Goggles 3 liveview over UDP (gui/recv/live_protocol.py), re-requested every second until a unit comes.

    On macOS (no RNDIS driver, #263), when no OS adapter has an address on the goggles' /24, the program speaks RNDIS
    itself: `usb_opener(local_port)` (gui/recv/usbnet.open_usb_udp_socket) gives a socket-like object that is
    connected and read exactly like the UDP socket. `net` is what this source learned: 'ready' (an address, or the
    RNDIS init succeeded), 'no_adapter' (macOS: neither), None (not known here; Windows asks netsetup)."""

    name = 'udp'

    def __init__(self, host=GOGGLES_HOST, port=GOGGLES_PORT, local_port=LOCAL_PORT, clock=time.monotonic,
                 platform=None, usb_opener=None):
        self.host, self.port, self.local_port = host, port, local_port
        self._clock = clock
        self._platform = sys.platform if platform is None else platform
        self._usb_opener = usb_opener
        self._usb_sock = None           # an opened USB link waiting for open()
        self.net = None
        self.via = ''                   # 'udp' (the OS network) or 'usb' (RNDIS over libusb, macOS)
        self.usb_problem = ''
        self._sock = None
        self._protocol = LiveProtocol()
        self._last_request = None
        self._streaming = False
        self.dropped = 0
        self.confirmed = False

    def _open_usb(self):
        opener = self._usb_opener
        if opener is None:
            from gui.recv.usbnet import open_usb_udp_socket as opener
        return opener(self.local_port)

    def ready(self):
        if link_address(self.host, self.port) is not None:
            if self._platform == 'darwin':
                self.net = 'ready'
            return True
        if self._platform != 'darwin':
            return False
        if self._usb_sock is None:
            try:
                self._usb_sock = self._open_usb()
            except OSError as error:
                self.net, self.usb_problem = 'no_adapter', str(error)
                return False
        self.net, self.usb_problem = 'ready', ''
        return True

    def open(self):
        address = link_address(self.host, self.port)
        pending, self._usb_sock = self._usb_sock, None
        if address is not None:
            if pending is not None:
                pending.close()             # the OS network is there after all: the normal socket
            self._sock, self.via = open_socket(address, self.host, self.port, self.local_port), 'udp'
        elif pending is not None:
            try:
                pending.connect((self.host, self.port))
                pending.settimeout(0.25)
            except OSError:
                pending.close()
                raise
            self._sock, self.via = pending, 'usb'
        else:
            raise OSError('this PC has no address on the goggles network (%s)' % self.host)
        self.restart()

    def restart(self):
        self._protocol = LiveProtocol()
        self._last_request = None
        self._streaming = False

    def read(self):
        sock = self._sock
        if sock is None:
            raise OSError('the link is not open')
        now = self._clock()
        if not self._streaming and (self._last_request is None or now - self._last_request >= 1.0):
            try:
                sock.send(self._protocol.create_handshake())
            except NOT_LISTENING:
                pass
            self._last_request = now
        try:
            data = sock.recv(65536)
        except (socket.timeout, *NOT_LISTENING):
            return None
        before = self._protocol.dropped_units
        result = self._protocol.accept(data)
        self.dropped += self._protocol.dropped_units - before
        if result.confirmed:
            self.confirmed = True
        if result.acknowledgement is not None:
            try:
                sock.send(result.acknowledgement)
            except OSError:
                pass
        if result.video is None:
            return None
        self._streaming = True
        return result.video

    def close(self):
        for sock in (self._sock, self._usb_sock):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        self._sock = self._usb_sock = None
