"""Lane 182-b006, A/B fixes 20.12: what the live A/B of the train build (build-7968783 against 1.8.1 build-9dba308,
19.12.2026) found, fixed without goggles. No ffmpeg, no Edge, no goggles.

1. Mid-start freeze (4 of 6 train runs, 0.23-0.64 s, 3.7-7.3 s after the start): the sender's own drop. ffmpeg gave
   its full 60 pictures a second, the drop-old queue threw one away as late and every picture after it up to the next
   keyframe by time. Annex-B pictures carry their read time; pictures read from the pipe together were each counted
   one period older than the one behind them, so 3 read in one go made the oldest "late". On the ffmpeg path (no key
   on demand) that guess must now pass CHAIN_FRESH_PERIODS; a picture's own age keeps FRESH_PERIODS.
2. Latency: Auto (latency) and Smooth (fps) back at 1.8.1's 30 Mbit/s; Sharpest stays 50.
3. "largest picture": the Quality rows count it at the rate the stream captures at on this screen, as Home >
   Current settings does while streaming (922 KB on every row against 878 KB on Home).
"""
from types import SimpleNamespace

import autotune
import eyepiece_pc as e
from gui import home, stream

P60 = 1 / 60


def _q(native=False):
    q = e.FreshQueue(60, 1, clock=lambda: 0.0)
    if native:
        q.on_need_idr = lambda: None
    return q


# 1. read bursts -------------------------------------------------------------------------------------------------------

def test_three_pictures_read_together_all_go_out_on_the_ffmpeg_path():
    q = _q()
    for name in ('P1', 'P2', 'P3'):
        q.put(name, False, t=1.0)                       # one read of ffmpeg's pipe: the same read time
    assert [q.pick(1.0005) for _ in range(3)] == [('P1', False), ('P2', False), ('P3', False)]
    assert (q.dropped, q.need_idr) == (0, False)


def test_a_start_key_read_with_two_pictures_goes_out():
    # r7 / r11: the start key at ~3.8 s was missing and the picture stood 0.23 s, one start-key period
    q = _q()
    q.put('K', True, t=2.0)
    q.put('P1', False, t=2.0)
    q.put('P2', False, t=2.0)
    assert q.pick(2.001) == ('K', True)
    assert q.pick(2.001) == ('P1', False) and q.pick(2.001) == ('P2', False)
    assert q.dropped == 0


def test_four_queued_are_still_a_backlog_and_dropped_up_to_the_key():
    q = _q()
    for name in ('P1', 'P2', 'P3', 'P4'):
        q.put(name, False, t=1.0)
    assert q.pick(1.0005) is None                       # 3 newer = 50 ms at 60 Hz: past CHAIN_FRESH_PERIODS
    assert q.need_idr and q.late_dropped == 1 and q.chain_dropped == 3
    q.put('K', True, t=1.02)
    assert q.pick(1.021) == ('K', True)


def test_own_age_keeps_two_periods():
    q = _q()
    q.put('P1', False, t=0.0)
    assert q.pick(0.035) is None and q.late_dropped == 1            # 35 ms old alone: late as before


def test_the_native_helper_keeps_two_periods_for_the_guess():
    q = _q(native=True)
    for name in ('P1', 'P2', 'P3'):
        q.put(name, False, t=1.0)
    assert q.pick(1.0005) is None and q.late_dropped == 1            # it asks for a key at once instead


def test_constants():
    assert (e.FRESH_PERIODS, e.CHAIN_FRESH_PERIODS) == (2, 3)
    assert round(_q().chain_limit * 1000, 1) == 50.0


# 2. presets -----------------------------------------------------------------------------------------------------------

def test_auto_and_smooth_are_back_at_30_mbit_sharpest_stays_50():
    lat = autotune.limits(autotune.Options())
    fps = autotune.limits(autotune.Options(), hybrid=True)
    assert (lat.preset, lat.fps, lat.mbit) == ('latency', 100, 30)
    assert (fps.preset, fps.fps, fps.mbit) == ('fps', 100, 30)
    assert autotune.limits(autotune.Options(preset='quality')).mbit == 50
    assert autotune.PRESETS['latency']['mbit_cap'] == autotune.PRESETS['fps']['mbit_cap'] == 30


# 3. "largest picture" on the Quality rows and on Home ------------------------------------------------------------------

def _plan(preset, fps, mbit, enc='h264_nvenc', capture='ddagrab'):
    return SimpleNamespace(preset=preset, fps=fps, mbit=mbit, vbv_frames=2, vbv_frames_set=False,
                           pipelines=[SimpleNamespace(encoder=enc, capture=capture)], encoder_preset={},
                           source='static')


def _home(fps, mbit, enc='h264_nvenc'):
    """Home > Current settings while streaming at `fps` (the `settings` event of gui/stream.Events)."""
    ev = stream.Events.__new__(stream.Events)
    ev._now, ev._change, ev._steps = dict.fromkeys(stream.SETTINGS_KEYS), None, stream.STEPS
    ev._buffer_for = (_plan('quality', 100, mbit, enc), enc)          # the plan the stream started from
    sent = []
    ev._emit = lambda name, payload: sent.append(payload)
    ev._settings(fps=fps, mbit=mbit, encoder=enc)
    return sent[-1]


def test_sharpest_row_on_a_60_hz_screen_is_homes_878_kb():
    row = home.plan_row(_plan('quality', 100, 50.0), screen_hz=60)
    live = _home(60, 50.0)                              # the train's G8: capture at 60 Hz, NVENC at 48
    assert row['vbv_bytes'] == live['vbv_bytes'] == 898576       # 878 KB, was 943,718 (922 KB) on the row
    assert row['encoder_mbit'] == live['encoder_mbit'] == 48.0


def test_rows_follow_the_preset():
    rows = {p: home.plan_row(_plan(p, 100, mbit), screen_hz=60)['vbv_bytes']
            for p, mbit in (('latency', 30.0), ('fps', 30.0), ('quality', 50.0))}
    assert rows == {'latency': 937500, 'fps': 937500, 'quality': 898576}      # 916, 916, 878 KB
    assert _home(60, 30.0)['vbv_bytes'] == 937500


def test_a_screen_under_60_hz_is_switched_to_60_and_counts_so():
    # the rig: 3840x2160 at 30 Hz, the stream at 1920x1080 at 60 Hz
    assert home.plan_row(_plan('quality', 100, 50.0), screen_hz=30)['vbv_bytes'] == 898576
    assert e.planned_capture_fps(100, 30, 'ddagrab', match_display=False) == 100


def test_a_fast_screen_or_another_grabber_keeps_the_plans_rate():
    assert home.plan_row(_plan('quality', 100, 50.0), screen_hz=144)['vbv_bytes'] == 943718
    assert home.plan_row(_plan('quality', 100, 50.0, capture='gdigrab'), screen_hz=60)['vbv_bytes'] == 943718
    assert home.plan_row(_plan('quality', 100, 50.0))['vbv_bytes'] == 943718              # refresh unknown
    assert e.planned_capture_fps(100, 59, 'ddagrab') == 60 and e.planned_capture_fps(50, 60, 'ddagrab') == 50
