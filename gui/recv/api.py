"""ReceiveApi: the window's `receive` namespace (contract: gui/jsapi.py ReceiveApi), lane 181-recv.

Part of Shramko Goggles Link (AGPL-3.0-or-later).

One ReceiveSession at a time. A start is refused while the PC -> goggles Session is busy, and gui/stream.py refuses
a PC -> goggles start while this receives (gui/recv/session.receiving). The network state is read in a thread of
its own every few seconds while nothing is received (one PowerShell call), so state() never waits for it. On Windows
Start reads it once more and, on needs_setup (again after every goggles power-on), runs the network step itself.

Two sources: 'live' (DJI's Live View over the OTG network, gui/recv/source.py) and 'screencast' (tinkerglass' Screen
Cast mod over tinkerglass' USB mode, gui/recv/screencast.py: the whole goggles screen). state()['sources'] lists
'screencast' only while goggles in tinkerglass' USB mode are found (read in a thread of its own, like the network);
start({'source': 'screencast'}) uses it and skips the network step.

The 'live' source has two paths. Goggles in this program's service mode (an adb Goggles 3, gui/recv/source.py
find_service_goggles): AdbLiveSource, the relay on the goggles reads DJI's service on 127.0.0.1:9003, so no network
step, no administrator permission, no reboot. Else: UdpLiveSource over the OTG network, as before. Start decides.
In service mode a PlaybackWatcher (gui/recv/playback.py) follows the goggles' Album player through their log and
shows the same file from a local copy while DJI's share is stopped; state()['vars'] fills the message's {name}/{pct}.
"""
import os
import sys
import threading
import time

from gui import i18n
from gui import jsapi as js
from gui.recv import netsetup
from gui.recv import playback
from gui.recv import screencast
from gui.recv import record as record_mod
from gui.recv import source as source_mod
from gui.recv.preview import find_ffmpeg
from gui.recv.session import ReceiveSession
from gui.recv.source import AdbLiveSource, UdpLiveSource

#: The only message keys the window gets (gui/ui/i18n has their texts).
MESSAGES = tuple('shell.rx_msg_' + k for k in (
    'idle', 'busy_pc', 'no_adapter', 'several', 'needs_setup', 'setup_cancelled', 'setup_failed', 'waiting_picture',
    'live', 'picture_stopped', 'no_ffmpeg', 'saved', 'record_failed', 'error',
    'tg_no_goggles', 'tg_not_installed', 'tg_busy', 'tg_no_frames', 'tg_ended', 'tile_off', 'share_paused',
    'playback', 'playback_copy'))
#: The sources start() takes: DJI's Live View (OTG network) and tinkerglass' Screen Cast (tinkerglass USB mode).
SOURCES = ('live', 'screencast')

NET_STATES = netsetup.STATES

#: How often the network state is read again while nothing is received.
NET_EVERY_S = 3.0

#: The recordings folder the person chose: a key of the window block of the program's settings.json.
FOLDER_KEY = 'recv_folder'


def saved_folder(base=None):
    """The recordings folder saved by choose_folder, or '' when none is saved or it no longer exists."""
    value = i18n.read_settings(base).get(FOLDER_KEY)
    return value if isinstance(value, str) and value and os.path.isdir(value) else ''


def save_folder(folder, base=None):
    """Keep `folder` in the window block (its other keys stay). True when the file was written."""
    def change(data):
        data['window'] = dict(data.get('window') or {}, **{FOLDER_KEY: str(folder)})
    try:
        return bool(i18n._settings().update(change, i18n.settings_path(base)))
    except Exception:  # noqa: BLE001 - an unwritable settings file keeps the folder for this run only
        return False


def _answer(ok, message, detail=''):
    return {'ok': bool(ok), 'message': message, 'detail': str(detail or '')}


def folder_dialog(start):
    """pywebview's folder dialog over the program window; the chosen folder or None."""
    import webview
    windows = getattr(webview, 'windows', None) or []
    if not windows:
        return None
    kind = getattr(getattr(webview, 'FileDialog', None), 'FOLDER', None)
    if kind is None:
        kind = getattr(webview, 'FOLDER_DIALOG')
    out = windows[0].create_file_dialog(kind, directory=start or '')
    if not out:
        return None
    return out[0] if isinstance(out, (list, tuple)) else out


def open_in_explorer(folder):
    os.startfile(folder)  # noqa: S606 - a folder of ours, opened in Explorer


class ReceiveApi(js.ReceiveApi):
    def __init__(self, session=None, emit=None, net_status=None, net_setup=None, make_source=None, ffmpeg=None,
                 folder=None, dialog=None, opener=None, net_every_s=NET_EVERY_S, clock=time.monotonic,
                 session_options=None, platform=None, settings_base=None, make_screencast=None, tg_present=None,
                 service_goggles=None, make_adb_source=None, make_playback=None):
        self._pc = session
        self._make_playback = make_playback or playback.for_source   # service mode only: Album playback on the PC
        self._service_goggles = service_goggles     # None: source_mod.find_service_goggles, looked up at each Start
        self._make_adb_source = make_adb_source or AdbLiveSource
        self._settings_base = settings_base     # None: the program's settings.json; tests pass a folder
        self._platform = sys.platform if platform is None else platform
        self._mac_net = 'no_adapter'    # macOS: what the last source learned (RNDIS over libusb, gui/recv/usbnet)
        self._emit = emit
        self._net_status = net_status or netsetup.status
        self._net_setup = net_setup or netsetup.setup
        self._make_source = make_source or UdpLiveSource
        self._make_screencast = make_screencast or screencast.ScreencastSource
        self._tg_present = tg_present or screencast.available
        self._tg = False                # goggles in tinkerglass' USB mode were found at the last read
        self._tg_at = None
        self._tg_thread = None
        self._source = 'live'           # the source of the last start
        self._find_ffmpeg = ffmpeg or find_ffmpeg
        self._folder = str(folder) if folder else ''
        self._dialog = dialog or folder_dialog
        self._opener = opener or open_in_explorer
        self._net_every_s = net_every_s
        self._clock = clock
        self._session_options = dict(session_options or {})
        self._lock = threading.Lock()
        self._rx = None
        self._net = 'unknown'
        self._net_at = None
        self._net_thread = None
        self._setting_up = False

    # -- helpers ------------------------------------------------------------------------------------------
    @property
    def folder(self):
        if not self._folder:        # first use: the folder saved by an earlier run, else Videos/Shramko Goggles Link
            self._folder = saved_folder(self._settings_base) or record_mod.default_folder()
        return self._folder

    def _pc_busy(self):
        try:
            return bool(self._pc is not None and self._pc.busy())
        except Exception:  # noqa: BLE001 - an unreadable Session counts as busy
            return True

    def _read_net(self):
        try:
            value = self._net_status()
        except Exception:  # noqa: BLE001
            value = 'unknown'
        self._net = value if value in NET_STATES else 'unknown'
        self._net_at = self._clock()

    def _refresh_net(self, block=False):
        if block:
            self._read_net()
            return
        due = self._net_at is None or self._clock() - self._net_at >= self._net_every_s
        if due and (self._net_thread is None or not self._net_thread.is_alive()):
            self._net_thread = threading.Thread(target=self._read_net, name='recv-net', daemon=True)
            self._net_thread.start()

    def _read_tg(self):
        try:
            value = bool(self._tg_present())
        except Exception:  # noqa: BLE001
            value = False
        self._tg, self._tg_at = value, self._clock()

    def _refresh_tg(self):
        due = self._tg_at is None or self._clock() - self._tg_at >= self._net_every_s
        if due and (self._tg_thread is None or not self._tg_thread.is_alive()):
            self._tg_thread = threading.Thread(target=self._read_tg, name='recv-tg', daemon=True)
            self._tg_thread.start()

    def _current_net(self):
        """The network state: Windows from netsetup (read in the background), macOS from the source itself."""
        if self._platform != 'darwin':
            return self._net
        rx = self._rx
        learned = getattr(rx.source, 'net', None) if rx is not None else None
        if learned in NET_STATES:
            self._mac_net = learned
        return self._mac_net

    def _running(self):
        return self._rx is not None and self._rx.running()

    # -- the contract -------------------------------------------------------------------------------------
    def state(self):
        rx = self._rx
        if rx is None:
            out = {'phase': 'idle', 'message': 'shell.rx_msg_idle', 'detail': '', 'vars': {}, 'preview_url': '',
                   'recording': False, 'record_file': '', 'folder': self.folder,
                   'stats': {'width': None, 'height': None, 'fps': None, 'mbps': None, 'pictures': None,
                             'dropped': None, 'seconds': None}}
        else:
            out = rx.snapshot()
            out['folder'] = self.folder
        if out['phase'] == 'live':
            self._net, self._net_at = 'ready', self._clock()
        elif self._platform != 'darwin':
            self._refresh_net()
        out['net'] = 'ready' if out['phase'] == 'live' else self._current_net()
        if rx is not None and self._running() and getattr(rx.source, 'name', '') == 'adb':
            out['net'] = 'ready'        # service mode: adb is the link, the OTG network is not used
        if not self._running():
            self._refresh_tg()
        out['source'] = self._source
        out['sources'] = ['live', 'screencast'] if (self._tg or self._source == 'screencast') else ['live']
        pc_busy = self._pc_busy()
        out['can_start'] = not self._running() and not self._setting_up and not pc_busy
        if pc_busy and out['phase'] in ('idle', 'error'):
            out['message'], out['detail'] = 'shell.rx_msg_busy_pc', ''
        return out

    def _refused(self):
        """The answer when a start cannot begin now (receiving, or the network step runs), else None."""
        if self._running():
            snap = self._rx.snapshot()
            return _answer(False, snap['message'], snap['detail'])
        if self._setting_up:
            return _answer(False, 'shell.rx_msg_needs_setup', 'the network step is running')
        return None

    def _network_first(self):
        """Windows: Start does the network step itself when it is needed, else None.

        Measured 18.12 (Goggles 3, firmware 01.00.16.00): every goggles power-on gives their RNDIS adapter a new MAC,
        Windows makes a new interface and 192.168.60.1 is gone, so the state is needs_setup again after each power-on.
        The state is read fresh here (the goggles may have been switched on a moment ago); on needs_setup the same step
        as the Set up USB network button runs, and its cancelled / failed answer is the answer of this start.
        """
        if self._platform == 'darwin' or self._pc_busy():
            return None
        self._refresh_net(block=True)
        if self._net != 'needs_setup':
            return None
        out = self.setup_network()
        return None if out['ok'] else out

    def _in_service_mode(self):
        """True when goggles in this program's service mode are on adb (runs adb; Start only, never state())."""
        if self._pc_busy():
            return False                # the start is refused below anyway; adb stays the Session's
        find = self._service_goggles or source_mod.find_service_goggles
        try:
            return find() is not None
        except Exception:  # noqa: BLE001 - not known: the OTG path, as before
            return False

    def start(self, opts):
        opts = opts if isinstance(opts, dict) else {}
        source = opts.get('source') if opts.get('source') in SOURCES else 'live'
        with self._lock:
            refused = self._refused()
        adb_mode = False
        if refused is None and source == 'live':
            adb_mode = self._in_service_mode()
            if not adb_mode:            # service mode needs no network step (no administrator permission)
                refused = self._network_first()
        if refused is not None:
            return refused
        with self._lock:
            refused = self._refused()
            if refused is not None:
                return refused
            if source == 'screencast':
                make = self._make_screencast
            else:
                make = self._make_adb_source if adb_mode else self._make_source
            extra = dict(self._session_options)
            if adb_mode and source == 'live':   # the goggles' log names the file their Album plays (playback.py)
                extra.setdefault('make_playback', self._make_playback)
            rx = ReceiveSession(make(), ffmpeg=self._find_ffmpeg(), folder=self.folder,
                                record=bool(opts.get('record')), net=self._current_net, **extra)
            rx.claim()                      # before the busy check: gui/stream.py sees it from here on
            if self._pc_busy():
                rx.release()
                return _answer(False, 'shell.rx_msg_busy_pc')
            rx.start()
            self._rx = rx
            self._source = source
        snap = rx.snapshot()
        return _answer(True, snap['message'], snap['detail'])

    def stop(self):
        rx = self._rx
        if rx is None or not rx.running():
            return _answer(True, 'shell.rx_msg_idle')
        rx.stop()
        return _answer(True, 'shell.rx_msg_idle')

    def record(self, on):
        rx = self._rx
        if rx is None or not rx.running():
            return _answer(False, 'shell.rx_msg_idle', 'nothing is received')
        ok, message, detail = rx.set_record(on is True)
        return _answer(ok, message, detail)

    def setup_network(self):
        with self._lock:
            if self._setting_up:
                return _answer(False, 'shell.rx_msg_needs_setup', 'the network step is running')
            self._setting_up = True
        try:
            try:
                out = self._net_setup() or {}
            except Exception as error:  # noqa: BLE001
                out = {'result': 'failed', 'detail': str(error)}
            self._refresh_net(block=True)
        finally:
            self._setting_up = False
        result, detail = out.get('result'), out.get('detail', '')
        if result == 'ok':
            return _answer(True, 'shell.rx_msg_idle', detail)
        if result == 'cancelled':
            return _answer(False, 'shell.rx_msg_setup_cancelled', detail)
        return _answer(False, 'shell.rx_msg_setup_failed', detail)

    def choose_folder(self):
        try:
            chosen = self._dialog(self.folder)
        except Exception as error:  # noqa: BLE001
            return _answer(False, 'shell.rx_msg_error', 'the folder dialog failed: %s' % error)
        if not chosen:
            return _answer(False, 'shell.rx_msg_idle', '')
        self._folder = str(chosen)
        save_folder(self._folder, self._settings_base)
        return _answer(True, 'shell.rx_msg_idle', self._folder)

    def open_folder(self):
        folder = self.folder
        try:
            os.makedirs(folder, exist_ok=True)
            self._opener(folder)
        except OSError as error:
            return _answer(False, 'shell.rx_msg_error', 'could not open %s: %s' % (folder, error))
        return _answer(True, 'shell.rx_msg_idle', folder)

    # -- Python only (not page methods) -------------------------------------------------------------------
    def _preview_feed(self, token):
        """gui/host.py /recv/live.mjpg: the JPEG stream for a viewer with the right token, else None (403)."""
        rx = self._rx
        return rx.preview_feed(token) if rx is not None else None

    def _close(self, wait=30.0):
        """The window closes: stop receiving and let the recording be saved (bounded by `wait`)."""
        rx = self._rx
        if rx is not None:
            rx.stop(wait=wait)
