"""FreshQueue with the native helper: when the key picture a wait is for is dropped as late, the helper is asked
once more (eyepiece-pc/eyepiece_pc.py, FreshQueue.pick).

After a drop that breaks the reference chain, and after a pause, the sender waits for a key picture and the helper
is asked for one. That key picture can come out of the queue late with a newer picture behind it; then it is dropped
like any late picture. Nobody asked for another, so nothing went out until the helper's next key picture by time.
With the fake helper, which makes none, nothing went out at all: on a busy machine
tests/test_native_sender_win.py::test_session_asks_the_helper_for_an_idr_when_a_pause_ends failed 1 run in 68.

The queue runs on a clock of its own here, so no test depends on how busy the machine is. Two tests go the whole
way through a session with the fake helper; their late key pictures are 100 s old against a limit of 10 s.

When the second key picture of a wait is dropped as late too, the queue asks again once in ask_again_s (the
session sets native_sender.KEY_REQUEST_GAP_S) while the wait lasts. A native stream has no key picture every second
(#311), so such a wait ended only with the restart of the pipeline.
"""
import time

import ep_protocol as ep
import eyepiece_pc as ep_pc
import native_sender as native
from test_native_sender_win import Pauser, run_session


def helper_queue(now):
    """A FreshQueue at 100 pictures a second (late = older than 20 ms) with the native helper's two hooks."""
    q = ep_pc.FreshQueue(100, 1, clock=lambda: now[0])
    asked, gone = [], []
    q.on_need_idr = lambda: asked.append(round(now[0], 3))
    q.on_drop = lambda: gone.append(round(now[0], 3))
    return q, asked, gone


def late_key_with_a_newer_picture(q, now, t):
    """A key picture stamped at t and a picture 10 ms behind it, seen by the sender 50 ms after the key picture."""
    q.put('key %.2f' % t, True, t)
    q.put('p %.2f' % t, False, t + 0.01)
    now[0] = round(t + 0.05, 3)
    return q.get(0)


def test_the_key_picture_after_a_pause_is_asked_for_again_when_it_is_dropped_as_late():
    now = [1.0]
    q, asked, gone = helper_queue(now)
    q.wait_for_key(1.0, held=True)                # a pause; at its end the session asks the helper itself
    assert late_key_with_a_newer_picture(q, now, 1.10) is None
    assert asked == [1.15] and len(gone) == 2 and q.need_idr
    assert (q.held, q.dropped) == (2, 0)          # still the pause's wait: held, not late
    q.put('key 2', True, 1.16)
    now[0] = 1.16
    assert q.get(0) == ('key 2', True) and not q.need_idr


def test_the_key_picture_after_a_broken_chain_is_asked_for_again_when_it_is_dropped_as_late():
    now = [0.0]
    q, asked, gone = helper_queue(now)
    q.put('p', False, 0.0)
    now[0] = 0.05
    assert q.get(0) is None and asked == [0.05]   # a late picture breaks the chain: the first request, as before
    assert late_key_with_a_newer_picture(q, now, 0.10) is None
    assert asked == [0.05, 0.15] and q.dropped == 3 and len(gone) == 3


def test_once_in_a_wait_and_the_restart_rule_counts_as_before():
    now = [0.0]
    q, asked, _gone = helper_queue(now)
    q.put('p', False, 0.0)
    now[0] = 0.05
    assert q.get(0) is None
    assert late_key_with_a_newer_picture(q, now, 0.10) is None
    assert late_key_with_a_newer_picture(q, now, 0.20) is None
    assert asked == [0.05, 0.15]                  # a sender that stays behind gets no key picture for each drop
    for i in range(5):                            # the pictures dropped while it waits ask for nothing
        q.put('p', False, 0.30 + i * 0.01)
        now[0] = 0.30 + i * 0.01
        assert q.get(0) is None
    assert asked == [0.05, 0.15]
    assert q.idr_wait_since == 0.05               # asking again does not start the wait again
    assert not q.need_restart(1.0)
    assert q.need_restart(2.40)                   # 2 keyframe periods without a key picture that could go out


def _dropped_at(q, now, t):
    """A picture that reaches the sender at t while it waits for a key picture: dropped."""
    q.put('p %.2f' % t, False, t)
    now[0] = t
    assert q.get(0) is None


def test_while_the_wait_lasts_the_helper_is_asked_again_once_in_the_gap():
    now = [0.0]
    q, asked, _gone = helper_queue(now)
    q.ask_again_s = 1.0
    q.put('p', False, 0.0)
    now[0] = 0.05
    assert q.get(0) is None                                        # the chain breaks: the first request
    assert late_key_with_a_newer_picture(q, now, 0.10) is None     # its key picture is late: asked again at once
    assert late_key_with_a_newer_picture(q, now, 0.20) is None     # that one too: not at once a third time
    for t in (0.5, 0.9, 1.1):
        _dropped_at(q, now, t)
    assert asked == [0.05, 0.15]                                   # under a second since the last request
    _dropped_at(q, now, 1.2)
    assert asked == [0.05, 0.15, 1.2]
    assert late_key_with_a_newer_picture(q, now, 1.25) is None     # late again: the next request waits for the gap
    for t in (1.5, 2.1):
        _dropped_at(q, now, t)
    assert asked == [0.05, 0.15, 1.2]
    _dropped_at(q, now, 2.25)
    assert asked == [0.05, 0.15, 1.2, 2.25]
    q.put('key', True, 2.27)
    now[0] = 2.27
    assert q.get(0) == ('key', True) and not q.need_idr            # the wait is over
    for t in (2.3, 3.4, 4.5):
        q.put('p', False, t)
        now[0] = t
        assert q.get(0) == ('p', False)
    assert asked == [0.05, 0.15, 1.2, 2.25]                        # and nobody is asked any more


def test_it_asks_again_with_no_picture_coming_and_the_restart_rule_counts_as_before():
    now = [0.0]
    q, asked, _gone = helper_queue(now)
    q.ask_again_s = 1.0
    q.put('p', False, 0.0)
    now[0] = 0.05
    assert q.get(0) is None
    assert late_key_with_a_newer_picture(q, now, 0.10) is None
    assert late_key_with_a_newer_picture(q, now, 0.20) is None
    now[0] = 0.9
    assert q.get(0) is None and asked == [0.05, 0.15]
    now[0] = 1.3                                  # a still screen: nothing came since; the sender's own tick asks
    assert q.get(0) is None and asked == [0.05, 0.15, 1.3]
    assert q.idr_wait_since == 0.05               # asking again does not start the wait again
    assert not q.need_restart(1.5)
    assert q.need_restart(2.40)                   # 2 keyframe periods without a key picture that could go out


def test_a_pause_is_not_a_wait_that_asks_again():
    now = [1.0]
    q, asked, _gone = helper_queue(now)
    q.ask_again_s = 1.0
    for tick in range(8):                         # 3.5 s of a pause: every tick starts the wait and its time again
        t = round(1.0 + tick * 0.5, 3)
        q.wait_for_key(t, held=True)
        for i in range(4):
            _dropped_at(q, now, round(t + 0.1 * (i + 1), 3))
    assert not asked and q.held == 32
    # the pause is over: the session asks the helper itself and tells the queue. If no key picture goes out in
    # a second from that request, the queue asks
    q.asked(4.9)
    for t in (5.0, 5.6, 5.85):
        _dropped_at(q, now, t)
    assert not asked
    _dropped_at(q, now, 5.95)
    assert asked == [5.95]


def test_without_the_gap_set_and_without_a_helper_nobody_is_asked_again():
    now = [0.0]
    q, asked, _gone = helper_queue(now)           # ask_again_s is 0 unless the session sets it
    assert q.ask_again_s == 0.0
    q.put('p', False, 0.0)
    now[0] = 0.05
    assert q.get(0) is None
    assert late_key_with_a_newer_picture(q, now, 0.10) is None
    assert late_key_with_a_newer_picture(q, now, 0.20) is None
    _dropped_at(q, now, 3.0)
    assert asked == [0.05, 0.15]
    f = ep_pc.FreshQueue(100, 1, clock=lambda: now[0])     # ffmpeg: no one to ask, whatever the gap says
    f.ask_again_s = 1.0
    f.wait_for_key(3.0)
    now[0] = 9.0
    assert f.get(0) is None and f.need_idr


def test_each_wait_may_ask_again():
    now = [0.0]
    q, asked, _gone = helper_queue(now)
    q.put('p', False, 0.0)
    now[0] = 0.05
    assert q.get(0) is None
    assert late_key_with_a_newer_picture(q, now, 0.10) is None
    q.put('key', True, 0.16)
    now[0] = 0.16
    assert q.get(0) == ('key', True)              # that wait is over
    q.put('p', False, 0.17)
    now[0] = 0.25
    assert q.get(0) is None                       # the chain breaks again: a new wait
    assert late_key_with_a_newer_picture(q, now, 0.30) is None
    assert asked == [0.05, 0.15, 0.25, 0.35]
    q.wait_for_key(0.40, held=True)               # every tick of a pause starts the wait again
    assert late_key_with_a_newer_picture(q, now, 0.50) is None
    assert asked[-1] == 0.55 and len(asked) == 5


def test_a_late_key_picture_with_nothing_newer_behind_it_goes_out_and_nobody_is_asked():
    now = [1.0]
    q, asked, gone = helper_queue(now)
    q.wait_for_key(1.0)
    q.put('key', True, 1.10)
    now[0] = 1.15
    assert q.get(0) == ('key', True)
    assert not asked and not gone and not q.need_idr


def test_ffmpeg_cannot_be_asked_and_drops_what_is_older_than_its_limit(monkeypatch):
    # 186-queue-freeze: a key 50 ms old with a newer picture now goes out on this path (up to CATCH_UP_AGE_S)
    now = [1.0]
    q = ep_pc.FreshQueue(100, 1, clock=lambda: now[0])
    q.wait_for_key(1.0)
    assert late_key_with_a_newer_picture(q, now, 1.10) == ('key 1.10', True) and q.get(0) == ('p 1.10', False)
    monkeypatch.setattr(ep_pc, 'CATCH_UP_AGE_S', 0.030)
    now = [1.0]
    q = ep_pc.FreshQueue(100, 1, clock=lambda: now[0])
    q.wait_for_key(1.0)
    assert q.on_need_idr is None
    assert late_key_with_a_newer_picture(q, now, 1.10) is None
    assert q.dropped == 2 and q.need_idr                # the picture behind the key goes with it
    q.put('key', True, 1.16)
    now[0] = 1.16
    assert q.get(0) == ('key', True)


def test_session_the_picture_comes_back_when_the_key_picture_after_a_pause_was_dropped_as_late(monkeypatch, tmp_path):
    """The whole way: the key picture the session asks for when the pause ends reaches the queue together with the
    picture behind it, 100 s old. It is dropped, the helper is asked again and the picture is back."""
    monkeypatch.setattr(ep_pc, 'FRESH_PERIODS', 1000)       # late = older than 10 s: only the one made late here
    pauser = Pauser(0.8, 1.3)
    real_put = ep_pc.FreshQueue.put
    held_back = []                                          # the key picture, until the next picture comes
    handed_over = []

    def put(self, item, key, t=None, disposable=False):
        if pauser.resumed_t is None or handed_over:
            return real_put(self, item, key, t, disposable)
        if not held_back:
            if not key:
                return real_put(self, item, key, t, disposable)
            held_back.append((item, self.clock() if t is None else t))
            return None
        with self.cond:                                     # both at once: the sender sees a newer one behind it
            real_put(self, held_back[0][0], True, held_back[0][1] - 100.0)
            real_put(self, item, key, t, disposable)
        handed_over.append(1)
        return None
    monkeypatch.setattr(ep_pc.FreshQueue, 'put', put)
    r, g, helper, seen, lines = run_session(monkeypatch, tmp_path, life_s=2.8, idle=pauser)
    assert handed_over, (pauser.resumed_t, helper)
    keys = [t for t, mtype, flags, _ in g.msgs if mtype == ep.EP_VIDEO and flags & ep.EP_FLAG_KEY]
    assert [t for t in keys if t >= pauser.resumed_t], (keys, pauser.resumed_t)      # the picture is back
    # the session's own request when the pause ended, and the queue's when that key picture was dropped
    assert [ln.split()[1:] for ln in helper].count(['idr']) == 2, helper


def test_session_the_picture_comes_back_when_two_key_pictures_in_a_row_were_dropped_as_late(monkeypatch, tmp_path):
    """The whole way: the key picture of the pause's end and the one the queue asks for at once are both handed over
    100 s old with a picture behind them. A second later the queue asks again, and the picture is back; before, such
    a wait ended with the restart of the pipeline."""
    monkeypatch.setattr(ep_pc, 'FRESH_PERIODS', 1000)       # late = older than 10 s: only the two made late here
    pauser = Pauser(0.8, 1.3)
    real_put = ep_pc.FreshQueue.put
    held_back = []                                          # a key picture, until the next picture comes
    made_late = []

    def put(self, item, key, t=None, disposable=False):
        if pauser.resumed_t is None or len(made_late) >= 2:
            return real_put(self, item, key, t, disposable)
        if not held_back:
            if not key:
                return real_put(self, item, key, t, disposable)
            held_back.append((item, self.clock() if t is None else t))
            return None
        with self.cond:                                     # both at once: the sender sees a newer one behind it
            real_put(self, held_back[0][0], True, held_back[0][1] - 100.0)
            real_put(self, item, key, t, disposable)
        made_late.append(1)
        del held_back[:]
        return None
    monkeypatch.setattr(ep_pc.FreshQueue, 'put', put)
    asked_t = []
    real_idr = native.NativeControl.idr

    def idr(self):
        asked_t.append(time.monotonic())
        return real_idr(self)
    monkeypatch.setattr(native.NativeControl, 'idr', idr)
    r, g, helper, seen, lines = run_session(monkeypatch, tmp_path, life_s=4.0, idle=pauser)
    assert len(made_late) == 2, (pauser.resumed_t, helper)
    keys = [t for t, mtype, flags, _ in g.msgs if mtype == ep.EP_VIDEO and flags & ep.EP_FLAG_KEY]
    assert [t for t in keys if t >= pauser.resumed_t], (keys, pauser.resumed_t)      # the picture is back
    # the session's own request at the pause's end, the queue's at once for the first late key picture, and the
    # queue's a gap later for the second
    assert [ln.split()[1:] for ln in helper].count(['idr']) == 3, helper
    # (the times are taken a moment after the queue's own, so a little under the gap is still the gap)
    assert len(asked_t) == 3 and asked_t[2] - asked_t[1] >= 0.9 * native.KEY_REQUEST_GAP_S, asked_t
    assert not [ln for ln in lines if 'restarting the pipeline' in ln], lines
