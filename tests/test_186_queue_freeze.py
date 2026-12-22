"""Lane 186-queue-freeze: the sender's own queue took pictures that arrive together for a backlog, dropped one, and the
goggles stood still up to the next key picture (0.2-0.9 s). Now a picture is late by the time it really waited, and a
short queue may drain. Replay on recorded and made-up arrival times (tests/u186_replay.py); no ffmpeg, no goggles."""
import re
import threading

import pytest

import deadman
import eyepiece_pc as e
import shramko_goggles_link as launcher
import timeline
import u186_replay as replay
from gui import stream

RUNS = replay.recorded()


# ---- replay ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('run', sorted(RUNS))
@pytest.mark.parametrize('together', [4, 5, 8])
def test_a_recorded_gap_is_no_longer_than_the_hole_in_the_capture(run, together):
    freeze, oldest, normal = replay.recorded_gap(e, run, RUNS[run], together)
    assert freeze <= together * 1000 / 60 + 15, 'the hole itself and one picture, not up to the next key'
    assert oldest <= 45 and normal <= 45


@pytest.mark.parametrize('fps', [60, 100])
@pytest.mark.parametrize('hole, together', replay.HOLES + ((0.064, 8), (0.250, 4)))
def test_a_burst_after_a_hole_does_not_freeze_the_picture(fps, hole, together):
    for freeze, oldest, normal in replay.bursts(e, fps, hole, together):
        assert freeze <= hole * 1e3 + 15
        assert oldest <= 60 and normal <= 60


@pytest.mark.parametrize('fps', [60, 100])
@pytest.mark.parametrize('length', replay.STALLS)
def test_a_link_that_stood_still_is_cut_and_back_to_normal_at_the_next_key(fps, length):
    for phase, (freeze, _oldest, normal) in zip(replay.PHASES, replay.stalls(e, fps, length)):
        to_key = (1.0 - (phase + 1.0 + length) % 1.0) * 1e3            # from the stall's end to the next key picture
        assert normal <= to_key + 15 and freeze <= length * 1e3 + to_key + 30
    rows = replay.steady(fps, 3.5 + length, 0.5)
    shown, q = replay.replay(e, rows, fps, stall=(1.0, 1.0 + length))
    assert q.late_dropped and q.dropped >= 0.5 * length * fps                 # cut, not sent late
    assert q.longest_wait <= e.CATCH_UP_AGE_S


@pytest.mark.parametrize('fps', [60, 100])
def test_a_stall_of_60_ms_is_caught_up_without_a_drop(fps):
    for freeze, _oldest, normal in replay.stalls(e, fps, 0.06):
        assert freeze <= 85 and normal <= 40


@pytest.mark.parametrize('fps', [60, 100])
@pytest.mark.parametrize('load', [0.9, 1.0, 1.1])
def test_a_slow_link_builds_no_standing_queue(fps, load):
    """After a 60 ms stall the link takes one picture per `load` periods: with 1.0 and more the queue cannot drain, and
    the wait it has then would stay for good."""
    rows = [(t, 1000, key) for t, _size, key in replay.steady(fps, 8.0, 0.5)]
    shown, q = replay.replay(e, rows, fps, stall=(1.0, 1.06), send_s=lambda t, _n: load / fps if t >= 1.0 else 0.001)
    late = [k for k, (t, read) in enumerate(shown) if t > 1.06 and t - read > (2 + load) / fps + replay.DECODE_S + 1e-6]
    # the picture in the write that stood still and one more; later one per cut at most, never two in a row
    assert len([k for k in late if shown[k][0] < 1.3]) <= 2
    later = [k for k in late if shown[k][0] >= 1.3]
    assert not any(b - a == 1 for a, b in zip(later, later[1:]))
    assert max(t - read for t, read in shown if t > 1.3) <= (2 + 2 * load) / fps + replay.DECODE_S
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


@pytest.mark.parametrize('away, cause', [(0.002, 'queue'), (0.080, 'link')])
def test_our_own_drops_are_not_blamed_on_the_link(away, cause):
    fw, sent, out = e.FlowWatch(clock=lambda: 100.0), 0, []
    q = _gap(away)
    for i in range(2):                                     # the same gap in two windows
        sent += 150
        q.late_dropped, q.chain_dropped = (i + 1) * 1, (i + 1) * 12
        q.link_dropped = (i + 1) * 13 if q.link_dropped else 0
        fc = e.FlowCounters()
        fc.add(1000, False)
        out += fw.window(dict(flow_counters=fc, sent=sent, dropped=0), q, 3.0, 60, 30)
    lows = [ln for ln in out if ln.startswith(e.LOW_RATE_PREFIX)]
    assert len(lows) == 1 and 'measured cause: %s (13 pictures ' % cause in lows[0]
    assert bool(stream.LOW_RATE_LINE.search(lows[0])) == (cause == 'link')     # the window's cable hint only for the link
