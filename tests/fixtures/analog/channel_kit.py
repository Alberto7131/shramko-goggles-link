"""Test-only helpers for the analog channel: Ed25519 key pairs made for the tests, a signer, a channel builder in the
contract's canonical form and a fake urlopen. Nothing here is a production key: the seeds below are sha256 of a fixed
label, the program never trusts them (gui/analog_channel.TRUSTED_KEYS holds only the contract's public keys); tests
hand them to ChannelStore(keys=...) under the production key names so the mainpc/laptop rule is exercised.
"""
from __future__ import annotations

import copy
import functools
import hashlib
import io
import json
import urllib.error

from gui import _ed25519 as ed

PREFIX = b'shramko-analog-channel/1\n'
REL = 'https://github.com/AndriiShramko/shramko-analog-fpv-link/releases/download/'
RAW = 'https://raw.githubusercontent.com/AndriiShramko/shramko-analog-fpv-link/channel/analog-channel.json'
JSD = 'https://cdn.jsdelivr.net/gh/AndriiShramko/shramko-analog-fpv-link@channel/analog-channel.json'


def seed(label):
    return hashlib.sha256(b'shramko-goggles-link analog TEST key, never trusted by the program: ' +
                          label.encode()).digest()


def _encodepoint(p):
    x, y = p
    return (y | ((x & 1) << 255)).to_bytes(32, 'little')


def _expand(sk):
    h = hashlib.sha512(sk).digest()
    a = int.from_bytes(h[:32], 'little')
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


@functools.lru_cache(maxsize=None)
def public(label):
    a, _ = _expand(seed(label))
    return _encodepoint(ed._scalarmult(ed._B, a))


def sign(label, msg):
    a, prefix = _expand(seed(label))
    pk = public(label)
    r = int.from_bytes(hashlib.sha512(prefix + msg).digest(), 'little') % ed._Q
    rb = _encodepoint(ed._scalarmult(ed._B, r))
    k = int.from_bytes(hashlib.sha512(rb + pk + msg).digest(), 'little') % ed._Q
    return rb + ((r + k * a) % ed._Q).to_bytes(32, 'little')


def keys():
    """The production key names bound to test keys."""
    return {'mainpc-2026-12': public('mainpc'), 'laptop-2026-12': public('laptop')}


def sha(tag):
    return hashlib.sha256(tag.encode()).hexdigest()


def version(ver, status='recommended', modes=('temporary', 'permanent'), kind='python', protocol='menu-cli/1',
            **extra):
    v = {
        'version': ver, 'status': status, 'modes': list(modes), 'colour': True,
        'zip_url': REL + ver + '/Shramko-Analog-FPV-Link-' + ver + '.zip', 'zip_size': 123456,
        'zip_sha256': sha(ver),
        'entry': {'kind': kind, 'path': ('analog_cli.py' if kind == 'python' else '_oneclick/launcher.ps1'),
                  'protocol': protocol},
        'min_ggl_version': '1.7.1', 'headline': 'Colour analog ' + ver, 'status_text': 'Bench tested.',
        'limits': ['Bench only.'], 'notes_url': 'https://github.com/AndriiShramko/shramko-analog-fpv-link/'
                                                'releases/tag/' + ver,
        'adb_version': '37.0.3-16887417', 'writes': ['/vendor/tinkerglass', '/data/tinkerglass'],
    }
    v.update(extra)
    return v


def firmwares():
    return [
        {'name': '01.00.1600', 'incremental': '38460', 'versions': [
            version('v0.5.1-alpha'),
            version('v0.5.2-alpha', status='test', modes=['temporary']),
        ]},
        {'name': '01.00.1400', 'incremental': '32055', 'versions': [
            version('v0.4.2-alpha', modes=['temporary'], kind='powershell', protocol='oneclick/1'),
            version('v0.3.1-alpha', status='old', modes=['temporary'], kind='powershell', protocol='oneclick/1'),
        ]},
    ]


def channel(serial=5, fws=None, contract=1, **top):
    doc = {'type': 'shramko-analog-channel', 'contract': contract, 'serial': serial,
           'published': '2026-12-13T15:00:00Z', 'firmwares': copy.deepcopy(fws if fws is not None else firmwares())}
    doc.update(top)
    return doc


def dump(doc):
    """The contract's canonical form: ASCII, keys sorted, one-space indent."""
    return (json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=True) + '\n').encode('ascii')


def signed(doc_or_bytes, label='mainpc', prefix=PREFIX):
    data = doc_or_bytes if isinstance(doc_or_bytes, bytes) else dump(doc_or_bytes)
    return data, sign(label, prefix + data)


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class FakeNet:
    """urlopen stand-in: `routes` maps a URL to bytes or an exception; anything else answers HTTP 404. Records every
    URL asked for."""

    def __init__(self, routes=None):
        self.routes = dict(routes or {})
        self.calls = []

    def serve(self, host_url, data, sig):
        self.routes[host_url] = data
        self.routes[host_url + '.sig'] = sig

    def __call__(self, url, timeout=None, **kw):
        url = getattr(url, 'full_url', url)
        self.calls.append(url)
        got = self.routes.get(url)
        if got is None:
            raise urllib.error.HTTPError(url, 404, 'Not Found', None, None)
        if isinstance(got, BaseException):
            raise got
        return _Resp(got)
