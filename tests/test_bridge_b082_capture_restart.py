"""B-082 (A-20261220-0007): on the bridge path the capture ended ~40 s after READY and the run stopped.

Integra, 1.8.2, ddagrab, --fps=100: READY, about 3284 frames, then 'Capture ended. See ...encoder-1.log'; the
window line had no hint for ddagrab, there was no retry and the report did not carry the encoder log.
Now: (a) a capture that ends after the picture was on is started once more per run (logged), never after a Stop;
(b) a second end (or a failed restart) ends the run with a non-empty hint, ddagrab too; (c) the run log, and so the
report through feedback.sanitise, carries the end of the encoder log. Fake engine, no device, no ffmpeg, no upstream.
"""
import sys
import threading
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'orchestrator'))
sys.path.insert(0, str(ROOT / 'eyepiece-pc'))

import bridge_goggles2 as bridge  # noqa: E402
import feedback  # noqa: E402

FLAG = '--experimental-bridge'
SERIAL = '0123456789ABCDEF'
ENCODER_LOG = ("Input #0, lavfi, from 'ddagrab=output_idx=0:framerate=100'\n"
               "  ffmpeg found at C:\\Users\\Alice Smith\\AppData\\Roaming\\ffmpeg\\bin\\ffmpeg.exe\n"
               "frame=  100 fps=100 q=23.0 size=1024KiB\rframe=  200 fps=100 q=23.0 size=2048KiB\n"
               "frame= 3284 fps= 76 q=23.0 size=90000KiB\n"
               "[Parsed_ddagrab_0 @ 0000] Failed to acquire next frame: DXGI_ERROR_ACCESS_LOST on ALICE-PC\n"
               "[Parsed_ddagrab_0 @ 0000] adapter " + SERIAL + "\n"
               "Error while filtering: Generic error in an external library\n")


def dev():
    return dict(bus_name='e3t', instance_id='USB\\VID_2CA3&PID_0020\\SIM', port='Port_#0003.Hub_#0002', code=None,
                verdict='not_zv902', layout={4: 'ff/43/01'})


def run(tmp_path, plan, argv=(), enc_text=ENCODER_LOG, monkeypatch=None):
    """run_bridge with fake engines; plan[i] is what engine i does: 'end' (picture on, then the capture ends),
    'early' (the capture ends before any picture), 'ok' (ends normally), 'stop' (the person pressed Stop, then the
    capture ended), 'ctrlc' (KeyboardInterrupt), 'novideo' (the goggles answered, then upstream's 'No video from
    display'), 'close' (the window close handler ran: `closed` set, stop cleared again to test that guard alone),
    'refused' (the transport factory recorded a refusal; needs `monkeypatch`), 'slow' (picture on, 0.3 s, then the
    capture ends). Returns (result or BridgeError text, engines, say, log)."""
    engines, said, logged, box = [], [], [], {}
    state = dict(refused=None, refused_as=None)
    if monkeypatch is not None:
        monkeypatch.setattr(bridge, 'transport_factory', lambda *a, **k: types.SimpleNamespace(state=state))

    class Engine:
        def __init__(self, settings, log_path, **kw):
            self.log_path, self.kw = Path(log_path), kw
            engines.append(self)

        def run(self):
            what = plan[len(engines) - 1]
            assert not self.log_path.exists()          # goggles-bridge's EventLog creates its file ('x')
            self.log_path.write_text('')
            enc = self.log_path.with_name(self.log_path.stem + '.encoder-1.log')
            enc.write_text(enc_text, encoding='utf-8')
            on = self.kw['on_event']
            on(dict(event='starting'))
            on(dict(event='connected', attempt=1))
            if what == 'ctrlc':
                raise KeyboardInterrupt
            on(dict(event='ready', model='Integra', identity='E3T ZV901'))
            if what == 'novideo':
                raise RuntimeError('No video from display. See %s' % enc)
            if what == 'early':
                raise RuntimeError('Capture ended. See %s' % enc)
            on(dict(event='streaming'))
            if what == 'ok':
                return
            if what == 'slow':
                time.sleep(0.3)
            if what == 'stop':
                self.kw['stop_event'].set()
            if what == 'close':
                threading.Thread(target=box['on_close'], args=('close',), daemon=True).start()
                assert self.kw['stop_event'].wait(5)
                self.kw['stop_event'].clear()          # the moment between `closed` and stop, held open
            if what == 'refused':
                state.update(refused='not Goggles 2 / Integra', refused_as=bridge.IdentityRefused)
            raise RuntimeError('Capture ended. See %s' % enc)

    def console_close(on_close):
        box['on_close'] = on_close
        return lambda: None

    up = types.SimpleNamespace(root=Path('.'), usb=types.SimpleNamespace(UsbTransportError=type('UE', (Exception,), {})),
                               session=types.SimpleNamespace(SessionError=type('SE', (Exception,), {})))
    up.engine = types.SimpleNamespace(
        BridgeEngine=Engine,
        BridgeSettings=lambda dll, ffmpeg, **kw: types.SimpleNamespace(windows=True, fps=100, bitrate_mbps=32,
                                                                       capture=kw.get('capture') or 'ddagrab',
                                                                       encoder='nvenc'),
        encoder_command=lambda s: ['ffmpeg', '-c:v', 'h264_nvenc', '-bf', '0', '-bufsize', '100000'])
    try:
        out = bridge.run_bridge(dev(), [FLAG, '--capture=ddagrab', *argv], said.append, logged.append,
                                log_dir=tmp_path, up=up, transport=lambda dll: pytest.fail('nothing opened'),
                                console_close=console_close)
    except bridge.BridgeError as e:
        out = str(e)
    return out, engines, said, logged


def test_capture_end_after_the_picture_restarts_once_and_streams_on(tmp_path):
    out, engines, said, logged = run(tmp_path, ['end', 'ok'])
    assert isinstance(out, dict)                       # the run went on: no error
    assert len(engines) == 2
    assert engines[1].log_path.name == engines[0].log_path.stem + '-restart.jsonl'
    assert bridge.CAPTURE_RESTART_TEXT in said
    assert sum(ln.startswith('bridge path: B-082 capture ended after the picture was on') for ln in logged) == 1
    assert 'The picture is back.' in said              # the second engine's picture, as after a lost link


def test_second_end_stops_with_a_hint_for_ddagrab(tmp_path):
    out, engines, said, logged = run(tmp_path, ['end', 'end', 'end'])
    assert len(engines) == 2                           # one restart per run, not more
    first, hint = out.split('\n', 1)
    assert first.startswith('Capture ended. See ') and first.endswith('-restart.encoder-1.log')
    assert 'The screen capture (ddagrab) stopped while the picture was on' in hint
    assert 'one automatic restart of the capture did not help' in hint
    assert '--capture=ddagrab' not in hint             # never the advice to use the capture that just failed


def test_restart_that_brings_no_picture_also_gets_the_hint(tmp_path):
    out, engines, said, logged = run(tmp_path, ['end', 'early'])
    assert len(engines) == 2
    assert 'one automatic restart of the capture did not help' in out


def test_stop_or_ctrl_c_never_restarts(tmp_path):
    out, engines, said, logged = run(tmp_path, ['stop', 'ok'])
    assert len(engines) == 1 and bridge.CAPTURE_RESTART_TEXT not in said
    out, engines, said, logged = run(tmp_path, ['ctrlc', 'ok'])
    assert isinstance(out, dict) and len(engines) == 1 and bridge.STOP_TEXT in said


def test_capture_end_before_any_picture_is_not_restarted(tmp_path):
    out, engines, said, logged = run(tmp_path, ['early', 'ok'])
    assert len(engines) == 1
    assert out.startswith('Capture ended. See ') and '\n' not in out   # the old text: no known cause, no picture


def test_normal_run_has_no_restart_and_no_tail(tmp_path):
    out, engines, said, logged = run(tmp_path, ['ok'])
    assert isinstance(out, dict) and len(engines) == 1
    assert not any('encoder log' in ln or 'B-082' in ln for ln in logged)


def test_the_report_carries_the_encoder_log_tail_masked(tmp_path):
    out, engines, said, logged = run(tmp_path, ['end', 'end'])
    run_log = tmp_path / 'run-20261220-191500.log'
    run_log.write_text('\n'.join(logged + ['Problem: ' + out.split('\n')[0]]) + '\n', encoding='utf-8')
    ctx = feedback.make_ctx(env={'USERNAME': 'alice', 'USERPROFILE': 'C:\\Users\\Alice Smith'},
                            full_name='Alice Smith', hostname='ALICE-PC')
    lines = feedback.collect(run_log, 'error', release='1.8.5', ctx=ctx).groups[1]['runLog']
    tail = [ln for ln in lines if ln.startswith('bridge path: encoder log | ')]
    assert len(tail) >= 2 * 4                          # both ends: before the restart and at the stop
    assert any('DXGI_ERROR_ACCESS_LOST' in ln for ln in tail)
    assert any('Generic error in an external library' in ln for ln in tail)
    progress = [ln for ln in tail if 'frame=' in ln]
    assert progress and all('frame= 3284' in ln for ln in progress)   # a run of progress lines is its last one
    joined = '\n'.join(lines)
    for private in (SERIAL, 'ALICE-PC', 'Alice', 'Users\\Alice'):
        assert private not in joined, private


# --- adversary review of f117f08b, L1-L5

@pytest.mark.parametrize('xs', [280, 286])
def test_L1_a_long_line_with_a_spaced_user_folder_keeps_no_part_of_the_name(tmp_path, xs):
    # the review's probe (286 x's) and the count whose old 300-character cut fell inside the surname
    enc = 'x' * xs + ' C:\\Users\\Jan Kowalski\\Videos\\a.mp4\n'
    out, engines, said, logged = run(tmp_path, ['end', 'end'], enc_text=enc)
    run_log = tmp_path / 'run-20261221-120000.log'
    run_log.write_text('\n'.join(logged) + '\n', encoding='utf-8')
    ctx = feedback.make_ctx(env={'USERNAME': 'jan', 'USERPROFILE': 'C:\\Users\\Jan Kowalski'},
                            full_name='Jan Kowalski', hostname='PC1')
    lines = feedback.collect(run_log, 'error', release='1.8.5', ctx=ctx).groups[1]['runLog']
    tail = [ln for ln in lines if ln.startswith('bridge path: encoder log | ')]
    assert len(tail) == 2 and all(ln.endswith('.mp4') for ln in tail), tail   # whole lines reach the sanitiser
    assert 'Kowa' not in '\n'.join(lines)


def test_L2_restart_that_answers_but_gives_no_picture_gets_the_hint(tmp_path):
    out, engines, said, logged = run(tmp_path, ['end', 'novideo'])
    assert len(engines) == 2
    first, hint = out.split('\n', 1)
    assert first.startswith('No video from display. See ')
    assert 'stopped while the picture was on' in hint and bridge.MID_STREAM_RESTARTED in hint


def test_L2_no_video_without_a_restart_keeps_the_old_text(tmp_path):
    out, engines, said, logged = run(tmp_path, ['novideo'])
    assert len(engines) == 1 and out.startswith('No video from display. See ') and '\n' not in out


def test_L3_stop_racing_a_capture_end_ends_as_a_stop(tmp_path):
    out, engines, said, logged = run(tmp_path, ['stop', 'ok'])
    assert len(engines) == 1 and out.startswith('Capture ended. See ') and '\n' not in out, out
    out, engines, said, logged = run(tmp_path, ['end', 'stop'])          # the stop races the restarted capture
    assert len(engines) == 2 and out.startswith('Capture ended. See ') and '\n' not in out, out


def test_L3_L5_window_close_never_restarts_and_gives_no_capture_hint(tmp_path):
    out, engines, said, logged = run(tmp_path, ['close', 'ok'])
    assert len(engines) == 1, 'a window close must never start the capture again'
    assert out.startswith('Capture ended. See ') and '\n' not in out, out
    assert any('stopping the engine' in ln for ln in logged)             # the close handler really ran


def test_L5_a_refusal_never_restarts(tmp_path, monkeypatch):
    out, engines, said, logged = run(tmp_path, ['refused', 'ok'], monkeypatch=monkeypatch)
    assert len(engines) == 1 and bridge.CAPTURE_RESTART_TEXT not in said


def test_L4_bridge_seconds_counts_from_the_first_start(tmp_path):
    out, engines, said, logged = run(tmp_path, ['slow', 'ok'], argv=['--bridge-seconds=5'])
    assert len(engines) == 2 and engines[0].kw['duration'] == 5
    assert 0 < engines[1].kw['duration'] <= 5 - 0.25, engines[1].kw['duration']
    out, engines, said, logged = run(tmp_path, ['slow', 'ok'], argv=['--bridge-seconds=1'])
    assert len(engines) == 1, 'less than RESTART_MIN_LEFT_S left: no restart'
