"""Lane 171-analog stage 6b-1: the panel's wiring into the window, the real channel serial 1 and package v0.5.1-alpha
(zip 570d9d16), the writes allowlist, no --channel, and the CLI changes 1-7 of the analog release (13.12).

No network, no adb, no goggles: the channel bytes are the real published file kept in the repo as the built-in copy,
the CLI runs are the fake Popen of tests/test_analog_runner.py.
"""
import inspect
import types

import pytest

import test_analog_read as tar
import test_analog_runner as tr
import gui.jsapi as js
from gui import analog as an
from gui import analog_channel as ch
from gui import analog_runner as ar
from gui import host
from gui import stream
from test_gui_spec_lane_modules import _spec_hiddenimports

# the standard modules the v0.5.1-alpha package imports (all 7 .py files of zip 570d9d16, read with ast)
ANALOG_STDLIB = ('argparse', 'collections', 'contextlib', 'ctypes', 'hashlib', 'io', 'json', 'ntpath', 'os', 'pathlib',
                 're', 'shutil', 'struct', 'subprocess', 'sys', 'tempfile', 'threading', 'time', 'uuid', 'zipfile')


# -- item 1: Desktop.analog, set_active with the PC screen's Session.busy, stream texts, hiddenimports ------------------
class _Session:
    def __init__(self):
        self.is_busy = False

    def busy(self):
        return self.is_busy

    def clean_stop(self, reason):
        return js.ok(clean=True, text='')


def test_desktop_makes_the_panel_active_with_the_sessions_busy(tmp_path, monkeypatch):
    monkeypatch.setattr(an, 'ACTIVE', None)
    w = tar.World(tmp_path)
    s = _Session()
    d = js.Desktop(js.HomeApi(), js.GogglesApi(), js.ReportApi(), s, analog=w.api)
    assert d.analog is w.api and an.ACTIVE is w.api
    assert w.api._session_busy == s.busy                    # the PC screen's own Session.busy, not the World's fake
    s.is_busy = True
    r = w.api.check()
    assert not r['ok'] and r['code'] == 'pc_screen' and w.fp.calls == []   # a running PC screen: the panel waits
    s.is_busy = False
    assert w.api.check()['ok'] is True


def test_desktop_without_a_panel_keeps_the_contract(monkeypatch):
    monkeypatch.setattr(an, 'ACTIVE', None)
    d = js.Desktop(js.HomeApi(), js.GogglesApi(), js.ReportApi(), _Session())
    assert not hasattr(d, 'analog') and an.ACTIVE is None
    assert js.public_methods(js.Desktop) == {'api_version': '(self)', 'version': '(self)', 'closing': '(self)'}


def test_host_build_wires_the_window_panel(tmp_path, monkeypatch):
    from test_gui_adversary import fake_analog_panel
    from test_gui_clean_stop import FakeCore
    monkeypatch.setattr(an, 'ACTIVE', None)
    spawned = []
    monkeypatch.setattr(host, 'analog_panel', fake_analog_panel(tmp_path, spawned))
    program = host.build([], guard='held', core=FakeCore())
    api = program.desktop.analog
    assert isinstance(api, an.AnalogApi) and an.ACTIVE is api
    assert api._session_busy == program.session.busy
    assert an.pc_screen_gate() is None and spawned == []


def test_window_api_builds_the_production_parts_without_reading_anything(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    calls = []
    monkeypatch.setattr(ch.ChannelStore, 'refresh', lambda self: calls.append('refresh'))
    api = an.window_api(emit=lambda *a: None)
    assert isinstance(api._runner, ar.Runner) and isinstance(api._packages, ch.PackageStore)
    assert calls == [] and list(tmp_path.iterdir()) == []   # no channel fetch, no folder made before the page asks


def test_analog_texts_are_known_stream_sentences():
    assert stream._KNOWN[stream.ANALOG_BUSY_TEXT] == 'py.stream.analog_busy'
    assert stream._KNOWN[stream.ANALOG_AFTER_TRY_TEXT] == 'py.stream.analog_after_try'


def test_the_build_has_the_panel_modules_and_the_packages_stdlib(tmp_path):
    listed = _spec_hiddenimports(tmp_path)
    assert {'gui._ed25519', 'gui.analog', 'gui.analog_channel', 'gui.analog_runner'} <= listed
    assert set(ANALOG_STDLIB) <= listed, sorted(set(ANALOG_STDLIB) - listed)


def test_the_page_sweep_of_the_panel_spawns_nothing_before_a_check(tmp_path, monkeypatch):
    """Every analog method the page can call (pywebview's exposure walk), with odd arguments, on a fresh panel: no CLI
    run, no session of the PC screen."""
    from test_gui_adversary import exposed_functions
    w = tar.World(tmp_path, nodes=[])
    fns = exposed_functions(types.SimpleNamespace(analog=w.api))
    assert {'analog.check', 'analog.install', 'analog.start', 'analog.remove'} <= set(fns)
    for name, fn in sorted(fns.items()):
        n = len([p for p in inspect.signature(fn).parameters.values() if p.default is p.empty])
        for arg in (None, True, 'R1', '--channel', 0):
            try:
                fn(*([arg] * n))
            except Exception:  # noqa: BLE001 - a refusal by exception is fine; only runs count
                pass
    assert w.fp.calls == []


# -- item 2: the writes allowlist against the real channel's lists -----------------------------------------------------
# `writes` of the three versions in the real channel serial 1 (analog repo branch `channel`, 13.12)
REAL_WRITES = {
    'v0.5.1-alpha': ['/cache/upgrade_test/', '/data/local/tmp/', '/data/tinkerglass/', '/data/vendor/tinkerglass/',
                     '/mnt/media_rw/sdcard0/DCIM/', '/vendor/tinkerglass/'],
    'v0.4.2-alpha': ['/data/local/tmp/shramko-v04/'],
    'v0.3.1-alpha': ['/data/local/tmp/', '/tmp/odji_rows.shm'],
}


@pytest.mark.parametrize('version', sorted(REAL_WRITES))
def test_every_real_writes_list_is_inside_the_allowlist(version):
    writes = REAL_WRITES[version]
    assert ch.writes_ok(writes) is True, [w for w in writes if not ch.write_allowed(w)]
    for w in writes:                                        # each one alone, too
        assert ch.writes_ok([w]) is True, w


def test_a_trailing_slash_names_a_folder_and_only_one():
    assert ch.write_allowed('/cache/upgrade_test/') and ch.write_allowed('/mnt/media_rw/sdcard0/DCIM/')
    for bad in ('/cache/upgrade_test//', '/cache/', '/mnt/media_rw/', '/tmp/', '/tmp/odji_rows.shm/', '//',
                '/cache/upgrade_test/../', '/system/', '/data/local/tmp/radio/'):
        assert ch.write_allowed(bad) is False, bad


def test_a_run_inside_folders_declared_with_a_slash_is_as_declared():
    writes = REAL_WRITES['v0.5.1-alpha']
    assert ch.wrote_as_declared(writes, ['/cache/upgrade_test/upgrade_info', '/cache/upgrade_test/.tmp.123',
                                         '/vendor/tinkerglass/current/bin/tgd', '/data/vendor/tinkerglass',
                                         '/mnt/media_rw/sdcard0/DCIM/100MEDIA/DJI_0001.MP4', '/data/tinkerglass/'])
    assert not ch.wrote_as_declared(writes, ['/tmp/odji_rows.shm'])           # allowed, but not this version's
    assert not ch.wrote_as_declared(writes, ['/cache/upgrade_testX'])
    assert not ch.wrote_as_declared(REAL_WRITES['v0.4.2-alpha'], ['/data/local/tmp/other'])
    assert ch.wrote_as_declared(REAL_WRITES['v0.3.1-alpha'], ['/tmp/odji_rows.shm', '/data/local/tmp/x'])
