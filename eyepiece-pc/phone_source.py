"""Receive a phone's H.264 stream over the local network and check it for the goggles (#287).

The phone app (shramko-goggles-link-mobile, M4) sends its screen as H.264 Annex-B, one
access unit per frame split at an AUD (the mobile plan's stream format, and the same
framing the Eyepiece sender already produces). This is the PC side of #287: it pairs with
the phone on the local network, takes that stream, and checks every access unit against
the encoder requirements the goggles' hardware decoder needs (docs/ARCHITECTURE.md
"Encoder requirements"). A stream that meets them is passed to the Eyepiece sender
unchanged - no re-encode; one that does not is refused with a clear message and never
sent as is.

Wire format (TCP, the phone connects out to this listener):
  1. the pairing code, one ASCII line ending in "\\n" - shared with the phone app, so a
     stray device on the network that does not know it is dropped before any video;
  2. the H.264 Annex-B elementary stream.
annexb.AccessUnitSplitter cuts the stream into access units at the AUDs, exactly as it
does for the encoder's own output, so the check below sees the same picture boundaries.

Scope of this first step (the rest of #287 is the sender integration): the per-picture
requirements an access unit shows on its own are checked here - it starts with an AUD, it
holds exactly one slice, and a keyframe (IDR) carries its SPS. The SPS-level requirements
(exactly 1920x1080, one reference picture per frame) and the stream-level ones (100 fps,
a keyframe every second) live in the SPS / over the whole stream and are checked by the
sender's existing ffprobe path (eyepiece-pc/selftest.py), which the integration reuses.
"""
from annexb import AccessUnitSplitter, is_idr, nal_types, vcl_count


def check_access_unit(au):
    """Check one access unit against the per-picture encoder requirements.

    Returns ``(ok, reason)``; ``reason`` is "" when ``ok``. This is the check the sender
    runs on every picture before it lets the phone's stream through to the goggles: a
    picture that fails is refused, never forwarded. It covers what an access unit shows
    on its own (docs/ARCHITECTURE.md "Encoder requirements"): it must open with an access
    unit delimiter, hold exactly one slice (the goggles' decoder takes one slice per
    frame), and a keyframe must carry its SPS so the decoder can start from it.
    """
    types = nal_types(au)
    if not types:
        return False, 'empty access unit'
    if types[0] != 9:
        return False, 'access unit does not start with an AUD (NAL 9)'
    slices = vcl_count(au)
    if slices == 0:
        return False, 'access unit holds no slice'
    if slices > 1:
        return False, '%d slices in one frame, the goggles decoder takes one slice per frame' % slices
    if is_idr(au) and 7 not in types:
        return False, 'keyframe (IDR) carries no SPS (NAL 7)'
    return True, ''


class PhoneStreamError(Exception):
    """The phone's stream is not what the goggles' decoder takes; the message is the reason."""


class PhoneReceiver:
    """Pairs with the phone on the local network, then yields its access units, each checked.

    ``pairing_code`` is the shared secret the phone app sends first. ``feed`` takes the raw
    bytes as they arrive and returns the whole access units they complete, each already
    checked by :func:`check_access_unit`; the first one that fails raises
    :class:`PhoneStreamError`, so the caller refuses the stream and sends none of its
    pictures. ``serve`` is the socket loop (pair from the connection, then yield); the
    sender integration drives it against the goggles' Eyepiece connection.
    """

    def __init__(self, pairing_code, max_au_bytes=4 * 1024 * 1024):
        self.pairing_code = pairing_code
        self.splitter = AccessUnitSplitter(max_au_bytes=max_au_bytes)
        self.paired = False

    def pair(self, line):
        """Validate the pairing-code line the phone sent before its stream."""
        if line.split(b'\n', 1)[0].strip().decode('ascii', 'replace') != self.pairing_code:
            raise PhoneStreamError('pairing code mismatch')
        self.paired = True

    def _checked(self, aus):
        out = []
        for au in aus:
            ok, reason = check_access_unit(au)
            if not ok:
                raise PhoneStreamError(reason)
            out.append(au)
        return out

    def feed(self, data):
        """Raw stream bytes in -> the whole, checked access units they complete."""
        if not self.paired:
            raise PhoneStreamError('stream before the pairing code')
        return self._checked(self.splitter.feed(data))

    def flush(self):
        """End of stream: the last picture, checked."""
        return self._checked(self.splitter.flush())

    def serve(self, conn):
        """Pair from a connected phone socket, then yield its checked access units."""
        buf = b''
        while b'\n' not in buf:
            data = conn.recv(256)
            if not data:
                raise PhoneStreamError('connection closed before the pairing code')
            buf += data
        line, buf = buf.split(b'\n', 1)
        self.pair(line)
        for au in self._checked(self.splitter.feed(buf)):
            yield au
        while True:
            data = conn.recv(1 << 16)
            if not data:
                break
            for au in self._checked(self.splitter.feed(data)):
                yield au
        for au in self._checked(self.splitter.flush()):
            yield au