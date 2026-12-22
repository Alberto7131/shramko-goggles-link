"""Lane 186-queue-freeze: the sender's own queue took pictures that arrive together for a backlog, dropped one, and the
goggles stood still up to the next key picture (0.2-0.9 s). Now a picture is late by the time it really waited, and a
short queue may drain. Replay on recorded and made-up arrival times (tests/u186_replay.py); no ffmpeg, no goggles."""
import re
import socket
import sys
import threading
import time
from types import SimpleNamespace

import pytest

import deadman
import eyepiece_pc as e
import shramko_goggles_link as launcher
import timeline
import u186_replay as replay
from gui import stream

RUNS = replay.recorded()
REFRESH = 1e3 / replay.PANEL_HZ


# ---- replay: from the read on this PC to the refresh of the goggles' panel -----------------------------------------------

@pytest.mark.parametrize('run', sorted(RUNS))
@pytest.mark.parametrize('together', [4, 5, 8])
def test_a_recorded_gap_is_no_longer_than_the_hole_in_the_capture(run, together):
    freeze, oldest, normal = replay.recorded_gap(e, run, RUNS[run], together)
    assert freeze <= together * 1000 / 60 + 2 * REFRESH + 5, 'the hole itself and one picture, not up to the next key'
    assert oldest <= (55 if together < 8 else 85) and normal <= 150


@pytest.mark.parametrize('hole, together', replay.HOLES + ((0.064, 8), (0.250, 4)))
def test_a_burst_at_60_fps_does_not_freeze_the_picture_and_is_worked_off(hole, together):
    for freeze, oldest, normal in replay.bursts(e, 60, hole, together):
        assert freeze <= hole * 1e3 + 2 * REFRESH + 5
        assert oldest <= 85 and normal <= 200


def _median(shown, a, b):
    ages = sorted((t - read) * 1e3 for t, read in shown if a <= t < b)
    return ages[len(ages) // 2]


@pytest.mark.parametrize('hole, together', [(0.030, 3), (0.060, 6), (0.090, 9)])
@pytest.mark.parametrize('seed', range(6))
def test_one_burst_at_100_fps_does_not_stay_in_the_goggles_display_queue(hole, together, seed):
    """The lead's limits: read to panel back at its median within 1.5 s, no still picture over 100 ms. The first version
    of this lane left 30 to 50 ms there for about a minute (review, finding 1)."""
    at = 10.0 + seed / 6 + 0.004
    rows = replay.with_hole(replay.holes_a_minute(100, 20, 0, 0, seed=seed), at, hole, together)
    shown, q = replay.replay(e, rows, 100)
    before, end = _median(shown, at - 3, at), at + hole
    for k in range(20):
        assert _median(shown, end + 1.5 + k * 0.3, end + 1.8 + k * 0.3) <= before + 5, k
    assert replay.summary(shown, 20)[4] <= 100


@pytest.mark.parametrize('hole, together, seed, at', [(0.060, 6, 46, 11.088), (0.090, 9, 25, 10.577)])
def test_a_burst_that_fits_the_budget_is_not_dropped_half_way(hole, together, seed, at):
    rows = replay.with_hole(replay.holes_a_minute(100, 22, 0, 0, seed=seed), at, hole, together)
    assert replay.summary(replay.replay(e, rows, 100)[0], 22)[4] <= 100


@pytest.mark.parametrize('hole, together, seed, at', [(0.060, 6, 7, 10.524), (0.030, 3, 1, 10.334)])
def test_one_picture_left_over_does_not_stay_either(hole, together, seed, at):
    """The key came 1 or 2 pictures off its time, so one picture too few was left out: the next key takes it."""
    rows = replay.with_hole(replay.holes_a_minute(100, 22, 0, 0, seed=seed, wobble=2), at, hole, together)
    shown, _q = replay.replay(e, rows, 100)
    assert _median(shown, at + hole + 2, at + hole + 5) <= _median(shown, at - 3, at) + 3


def _behind(ahead, fps=100):
    """A queue whose panel still has `ahead` pictures to show at 1.0 s, half a second before the next key."""
    q = e.FreshQueue(fps, 1, clock=lambda: 0.0)
    q.panel = e.PanelLead()
    q.put('K', True, t=0.5)
    assert q.pick(0.501) == ('K', True) and q.pick(0.502) is None
    q.panel.free = 1.0 + ahead / q.panel.hz
    return q


def test_a_key_picture_waiting_behind_takes_the_place_of_the_late_ones():
    q = _behind(4)
    for item in ('a', 'b', 'K2', 'c'):
        q.put(item, item == 'K2', t=1.0)
    assert q.pick(1.0) == ('K2', True) and q.dropped == 2
    q = _behind(0)                                         # not behind: all of them go
    for item in ('a', 'K2'):
        q.put(item, item == 'K2', t=1.0)
    assert q.pick(1.0) == ('a', False)


def test_the_count_ends_at_the_places_the_display_queue_has():
    """The goggles refuse a picture that finds no place: it is never shown and adds no delay."""
    lead = e.PanelLead()
    for _ in range(e.BURST_MAX):
        lead.sent(1.0)
    assert e.PANEL_QUEUE <= lead.ahead(1.0) < e.PANEL_QUEUE + 1.01


@pytest.mark.parametrize('per_minute, hole, still_max', [(43, 0.050, 18), (43, 0.064, 18), (193, 0.064, 42)])
def test_many_holes_at_100_fps_keep_the_latency_limit(per_minute, hole, still_max):
    """p95 at most 35 ms. The price is a longer still picture, never longer than up to the next key."""
    rows = replay.holes_a_minute(100, 300, per_minute, hole)
    median, p95, _p99, still, longest = replay.summary(replay.replay(e, rows, 100)[0], 300)
    assert median <= 15 and p95 <= 35
    assert still <= still_max and longest <= 1100


@pytest.mark.parametrize('per_minute, p95_max', [(0, 16), (43, 25), (193, 40)])
def test_60_fps_never_freezes_for_the_panel(per_minute, p95_max):
    median, p95, _p99, still, longest = replay.summary(
        replay.replay(e, replay.holes_a_minute(60, 300, per_minute, 0.064), 60)[0], 300)
    assert median <= 12 and p95 <= p95_max
    assert still <= 0.5 and longest <= 125


def test_a_budget_of_all_the_time_never_drops_up_to_the_key(monkeypatch):
    monkeypatch.setattr(e, 'LATE_SHARE', 1.0)               # the one number of the trade
    median, p95, _p99, still, longest = replay.summary(replay.replay(e, replay.holes_a_minute(100, 300, 43, 0.064), 100)[0], 300)
    assert still == 0 and longest <= 100 and p95 > 55


def test_a_panel_slower_than_thought_is_learned_from_the_receivers_own_lines():
    """A panel at 60 Hz with a stream of 60: a burst stays there for good unless the sender learns the rate."""
    rows = replay.holes_a_minute(60, 110, 0, 0)
    for at in (20.2, 60.3):
        rows = replay.with_hole(rows, at, 0.060, 4)
    shown, q = replay.replay(e, rows, 60, hz=60.0)
    assert abs(q.panel.hz - 60.0) < 0.5
    assert _median(shown, 50, 60) <= _median(shown, 5, 20) + 5
    assert _median(shown, 62, 64) <= _median(shown, 5, 20) + 5      # known now: gone at the next key
    shown, _q = replay.replay(e, rows, 60, hz=60.0, model=False)
    assert _median(shown, 50, 60) >= 60                             # without the count it stays


def test_a_stream_faster_than_the_panel_is_not_cut_for_it():
    rows = replay.holes_a_minute(120, 30, 0, 0)             # --fps 120: the display refuses the surplus itself
    shown, q = replay.replay(e, rows, 120)
    assert q.dropped == 0 and replay.summary(shown, 30)[4] <= 40


@pytest.mark.parametrize('fps', [60, 100])
@pytest.mark.parametrize('length', replay.STALLS)
def test_a_link_that_stood_still_is_cut_and_back_to_normal_at_the_next_key(fps, length):
    for phase, (freeze, _oldest, normal) in zip(replay.PHASES, replay.stalls(e, fps, length)):
        to_key = (1.0 - (phase + 1.0 + length) % 1.0) * 1e3            # from the stall's end to the next key picture
        assert normal <= to_key + 40 and freeze <= length * 1e3 + to_key + 40
    rows = replay.steady(fps, 3.5 + length, 0.5)
    shown, q = replay.replay(e, rows, fps, stall=(1.0, 1.0 + length))
    assert q.late_dropped and q.dropped >= 0.5 * length * fps                 # cut, not sent late
    assert q.longest_wait <= e.CATCH_UP_AGE_S


@pytest.mark.parametrize('fps', [60, 100])
def test_a_stall_of_60_ms_is_caught_up_without_a_freeze(fps):
    for freeze, _oldest, normal in replay.stalls(e, fps, 0.06):
        assert freeze <= 100 and normal <= (200 if fps == 60 else 1100)


@pytest.mark.parametrize('fps', [60, 100])
@pytest.mark.parametrize('load', [0.9, 1.0, 1.1])
def test_a_slow_link_builds_no_standing_queue(fps, load):
    """After a 60 ms stall the link takes one picture per `load` periods: with 1.0 and more the queue cannot drain, and
    the wait it has then would stay for good."""
    rows = [(t, 1000, key) for t, _size, key in replay.steady(fps, 8.0, 0.5)]
    shown, q = replay.replay(e, rows, fps, stall=(1.0, 1.06), send_s=lambda t, _n: load / fps if t >= 1.0 else 0.001)
    panel = replay.DECODE_S + 1.1 / replay.PANEL_HZ                # decoded, then at most one refresh and the picture before
    late = [k for k, (t, read) in enumerate(shown) if t > 1.07 and t - read > (2 + load) / fps + panel]
    # the picture in the write that stood still and one more; later one per cut at most, never two in a row
    assert len([k for k in late if shown[k][0] < 1.3]) <= 2
    later = [k for k in late if shown[k][0] >= 1.3]
    assert not any(b - a == 1 for a, b in zip(later, later[1:]))
    assert max(t - read for t, read in shown if t > 1.3) <= (2 + 2 * load) / fps + panel
    assert q.longest_wait <= e.CATCH_UP_AGE_S


# ---- the rule ----------------------------------------------------------------------------------------------------

def _queue(n, t=1.0, fps=60, key_last=False):
    q = e.FreshQueue(fps, 1, clock=lambda: 0.0)
    for k in range(n):
        q.put(k, key_last and k == n - 1, t=t)
    return q


def test_twelve_waiting_go_out_thirteen_are_more_than_the_goggles_hold():
    q = _queue(12)
    assert [q.pick(1.001 + k * 0.002) for k in range(12)] == [(k, False) for k in range(12)]
    assert q.dropped == 0
    q = _queue(13)
    assert q.pick(1.001) is None and (q.late_dropped, q.chain_dropped) == (1, 12)
    assert e.BURST_MAX <= replay.RECV_CAP - 4


def test_a_late_queue_gets_one_catch_up_time_only():
    q = e.FreshQueue(60, 1, clock=lambda: 0.0)
    for k in range(10):
        q.put(k, False, t=1.0 + k * 0.001)
    for k in range(7):                                     # 40 ms waited, over 2 periods: the catch-up begins, 8 ms a send
        assert q.pick(1.040 + k * 0.008) == (k, False)
    assert q.pick(1.096) is None and q.need_idr            # 56 ms later and still over: a standing queue
    assert (q.late_dropped + q.chain_dropped, q.items) == (3, [])
    q.put('K', True, t=1.099)
    assert q.pick(1.100) == ('K', True)
    for k in range(3):
        q.put(k, False, t=1.101)
    for k in range(3):                                     # the queue had been empty: a new catch-up time
        assert q.pick(1.140 + k * 0.002) == (k, False)


def test_a_link_hardly_faster_than_the_pictures_is_cut_after_one_late_picture():
    q = _queue(4)
    assert q.pick(1.040) == (0, False)
    assert q.pick(1.049) is None and q.need_idr            # that send took 9 ms, over half a period: it hardly drains


def test_older_than_the_limit_is_cut_the_last_one_alone_goes():
    q = _queue(3)
    assert q.pick(1.101) is None and q.late_dropped == 3
    q = _queue(1)
    assert q.pick(1.300) == (0, False)                     # nothing newer: dropping it would only freeze the picture


def test_capture_times_keep_the_old_limit():
    # --framing flv: the age comes from the capture, so it is not a wait in this queue that could drain
    q = _queue(2)
    q.by_capture = True
    assert q.pick(1.035) is None and q.late_dropped == 2


def test_the_native_helper_is_unchanged():
    q = e.FreshQueue(60, 1, clock=lambda: 0.0)
    asked = []
    q.on_need_idr = lambda: asked.append(1)
    for k in range(3):
        q.put(k, False, t=1.0)
    assert q.pick(1.0005) is None and asked == [1] and q.late_dropped == 1


S4 = b'\x00\x00\x00\x01'


def test_eight_pictures_in_one_read_of_the_pipe_reach_the_sender():
    def au(key):
        head = b'\x67\x64\x00\x28\xac\xd9\x40\x78' + S4 + b'\x68\xeb\xe3\xcb' + S4 + b'\x65' if key else b'\x41'
        return S4 + b'\x09\xf0' + S4 + head + b'\x88' * 200
    chunks = [b''.join([au(True)] + [au(False)] * 7)]
    stats = dict(filler_bytes=0, flow_counters=e.FlowCounters())
    q = e.FreshQueue(60, 1)
    reader = threading.Thread(target=e.encoder_reader, args=(
        type('Out', (), {'read': lambda self, _n: chunks.pop(0) if chunks else b''})(), q, e.PileUpGuard(), stats,
        e.PtsClock()))
    reader.start()
    reader.join(5)
    got = []
    while True:
        item = q.get(0.5)
        if item is e.FreshQueue.END:
            break
        assert item is not None
        got.append(item[1])
    assert got == [True] + [False] * 7 and q.dropped == 0
    assert stats['flow_counters'].waits()[1] == 8


# ---- the log -----------------------------------------------------------------------------------------------------

def _gap(away):
    q = e.FreshQueue(60, 1, clock=lambda: 0.0)
    q.put('K', True, t=1.0)
    assert q.pick(1.001) == ('K', True)
    assert q.pick(1.001 + away) is None
    for k in range(13):
        q.put(k, False, t=1.064)
    assert q.pick(max(1.065, 1.001 + away)) is None
    q.put('K2', True, t=1.9)
    assert q.freeze is None                                # not before the key that ends it has gone
    assert q.pick(1.901) == ('K2', True)
    return q


def test_one_line_per_gap_with_what_the_queue_saw():
    q = _gap(0.002)
    line = e.freeze_line(q.freeze, 6.83)
    assert line == ("Low picture rate: picture frozen 900 ms at 6.8 s: the sender's queue dropped 13 pictures (1 late, "
                    "12 up to the key picture); 13 were waiting, 64 ms since the picture before, the send before took "
                    "2 ms.")
    q.freeze = None
    q.put('P', False, t=1.95)
    assert q.pick(1.951) == ('P', False) and q.freeze is None
    # always in the log, never progress for the watchdog, nothing new in the window
    logged = []
    assert launcher.flow_stats_line(line, {'n': 0}, lambda ln, mark=True: logged.append(ln)) and logged == [line]
    assert line.startswith(deadman.FLOW_LINES) and not deadman.ShownProgress()(line)
    assert not stream.LOW_RATE_LINE.search(line)


def test_a_wait_the_program_asked_for_is_no_gap():
    q = _gap(0.002)
    q.freeze = None
    for k in range(13):
        q.put(k, False, t=2.0)
    assert q.pick(2.001) is None and q.broke is not None
    q.wait_for_key(2.01, held=True)                        # a pause begins in the middle of it
    q.put('K', True, t=3.0)
    assert q.pick(3.001) == ('K', True) and q.freeze is None


def test_the_send_line_says_how_the_pictures_came_and_stays_readable():
    fc = e.FlowCounters()
    for t in (1.0, 1.0167, 1.0807, 1.0808, 1.0809, 1.081, 1.0977):
        fc.add(1000, False, t)
    note = e.wait_note(fc)
    assert note == ' | longest wait for a picture 64 ms, most at once 4 (last 30 s), waits over 50 ms 1'
    for _ in range(9):                                     # the log gets one send line in ten
        assert e.wait_note(fc) == note
    assert e.wait_note(fc) == ' | longest wait for a picture 0 ms, most at once 0 (last 30 s), waits over 50 ms 1'
    assert e.wait_note(None) == ''
    line = ('send  60.0 fps avg |  30.0 Mbit/s | keys 9 | late-dropped 0 | shown 99 dropped 4 decode 1234us | send->push '
            'p95 9 ms' + note + ' | send 59.9 fps | lat p50 4.0 p95 9.0 ms | shown 59.9 fps | paused False')
    st = timeline.parse_stats(line)
    assert (st['shown'], st['send_fps'], st['lat_p95_ms']) == (99, 59.9, 9.0)
    assert re.search(r'lat_line \+ wait_note\(', open(e.__file__, encoding='utf-8').read())


def _windows(rows, fps, send_s=None):
    """The replay's drops as the session's 3 s windows see them -> the low rate lines."""
    shown, q = replay.replay(e, rows, fps, send_s=send_s)
    fw, out = e.FlowWatch(clock=lambda: 100.0), []
    for i in (1, 2, 3):                                    # the run cut into three equal windows
        fc = e.FlowCounters()
        fc.add(1000, False)
        part = type('Q', (), {k: getattr(q, k) * i // 3 for k in ('late_dropped', 'chain_dropped', 'link_dropped')})
        out += fw.window(dict(flow_counters=fc, sent=(len(rows) - q.dropped) * i // 3, dropped=0), part, rows[-1][0] / 3, fps, 30)
    return [ln for ln in out if ln.startswith(e.LOW_RATE_PREFIX)]


@pytest.mark.parametrize('fps', [60, 100])
@pytest.mark.parametrize('load', [1.1, 1.3, 1.6, 1.9, 2.2])
def test_a_link_too_slow_for_the_stream_is_named_and_the_window_says_so(fps, load):
    lows = _windows(replay.holes_a_minute(fps, 30, 0, 0), fps, send_s=lambda _t, _n: load / fps)
    assert len(lows) == 1 and 'measured cause: link (' in lows[0]
    assert stream.LOW_RATE_LINE.search(lows[0])            # "Try another USB port or cable" in the window


def test_our_own_drops_over_a_good_link_are_not_blamed_on_it():
    lows = _windows(replay.holes_a_minute(100, 60, 193, 0.064), 100)
    assert len(lows) == 1 and "measured cause: queue (" in lows[0] and "dropped by the sender's own queue" in lows[0]
    assert not stream.LOW_RATE_LINE.search(lows[0])


def test_gap_lines_have_a_limit_a_minute_and_say_what_was_left_out():
    log, gap = e.GapLog(), _gap(0.002).freeze
    lines = [log.line(gap, 100.0 + k, 1.0) for k in range(20)]
    assert [bool(ln) for ln in lines] == [True] * e.GAP_LINES + [False] * (20 - e.GAP_LINES)
    line = log.line(gap, 160.5, 61.0)
    assert line.endswith(' %d more since the last such line, %.0f ms in all.' % (20 - e.GAP_LINES, 900 * (20 - e.GAP_LINES)))
    assert 'more since' not in log.line(gap, 161.5, 62.0)
    assert log.line(dict(gap, s=0.09), 300.0, 200.0) is None


def test_a_gap_that_ends_in_an_encoder_restart_is_one_gap():
    q = e.FreshQueue(60, 1, clock=lambda: 0.0)
    q.put('K', True, t=1.0)
    q.pick(1.001)
    for k in range(13):
        q.put(k, False, t=1.064)
    assert q.pick(1.065) is None
    new = e.FreshQueue(60, 1, clock=lambda: 0.0)
    new.broke = q.gap()
    new.put('K', True, t=3.5)
    assert new.pick(3.501) == ('K', True)
    f = new.freeze
    assert (round(f['s'], 3), f['late'], f['chain'], f['restarts']) == (2.5, 1, 12, 1)
    assert e.freeze_line(f, 2.0).endswith(' The encoder was restarted in it (1).')
    assert e.FreshQueue(60, 1).gap() is None


def _session(monkeypatch, gop, life_s, **more):
    from test_idr_wait_slow_capture import FAKE
    from test_resume_after_pause import DARK, Receiver
    monkeypatch.setattr(e, 'BURST_MAX', 0)                 # every picture but a key alone is a backlog
    monkeypatch.setattr(e, 'encoder_command', lambda *a, **k: [sys.executable, FAKE, '60', str(gop)])
    rx, lines = Receiver(life_s), []
    args = SimpleNamespace(source='desktop', mbit=40, display=0, keyframe_seconds=1, frames=0, host='127.0.0.1',
                           port=rx.port, headtrack=False, opentrack_port=0, blind_seconds=1e9, on_stats=lines.append,
                           on_goggles_log=lambda s: None, on_picture=lambda *a: None, pause_frame=DARK, **more)
    return e.session(args, 'ffmpeg', 'ddagrab', 'h264_nvenc', 60), args, [ln for ln in lines if 'picture frozen' in ln]


def test_the_session_counts_what_it_sends_and_takes_an_open_gap(monkeypatch):
    made = []

    class Lead(e.PanelLead):
        def __init__(self):
            super().__init__()
            self.n = 0
            made.append(self)

        def sent(self, now):
            self.n += 1
            super().sent(now)

    monkeypatch.setattr(e, 'PanelLead', Lead)
    q = e.FreshQueue(60, 1, clock=time.monotonic)
    now = time.monotonic()
    q.put('K', True, t=now)
    q.pick(now)
    for k in range(13):
        q.put(k, False, t=now + 0.06)
    assert q.pick(now + 0.06) is None
    _r, _args, lines = _session(monkeypatch, 30, 3.0, open_gap=q.gap())
    assert len(made) == 1 and made[0].n >= 4          # BURST_MAX 0: the keys go, 2 a second
    assert ' The encoder was restarted in it (1).' in lines[0]


def test_a_line_of_the_receivers_log_reaches_the_count():
    import ep_protocol as ep
    text, got = b'dispout: pushed 600, returned 598, reclaimed (display drops) 0, errors 0', []
    ours, theirs = socket.socketpair()
    theirs.sendall(ep.header(ep.EP_LOG, len(text)) + text)
    theirs.close()
    lead = SimpleNamespace(report=lambda line, now: got.append((line, abs(now - time.monotonic()) < 1)))
    e._read_receiver(ours, dict(goggles_log=[], panel=lead), None, threading.Event(), lambda s: None)
    ours.close()
    assert got == [(text.decode(), True)] and e.DISPLAY_LINE.search(text.decode())


def test_the_session_writes_the_gap_line_and_hands_an_open_gap_on(monkeypatch):
    _r, args, lines = _session(monkeypatch, 30, 3.0)
    assert lines and all(ln.startswith(e.LOW_RATE_PREFIX) for ln in lines) and len(lines) <= e.GAP_LINES
    r, args, lines = _session(monkeypatch, 100000, 6.0)
    assert (r['reason'], r['err'][:11]) == ('restart', 'no keyframe') and not lines
    assert args.open_gap['restarts'] == 1 and args.open_gap['since'] > 0
