"""Lane 186-queue-freeze replay harness: arrival times of pictures through the sender's own FreshQueue, on a clock of
its own (no thread, no sleep, no ffmpeg, no goggles).

    python -X utf8 tests/u186_replay.py --old c1ffce3d        the table old code against this tree's

Three models, all with numbers measured on the 94 recorded rig runs of 19.-22.12.2026 (302,000 pictures):
- the sender picks PICK_S after a picture was read, one send takes SEND_S + size / SEND_BPS; a write that meets a
  stall of the link ends when the stall ends;
- the receiver on the goggles (eyepiece_bridge.c): 16 pictures; a key picture throws away what waits when more than
  one waits; a 17th picture throws all of it away and waits for a key;
- it shows a waiting picture every DECODE_S.

A recorded gap (tests/data/u186_gaps.csv, cut from the runs' sends.csv) has no rows for the pictures the queue dropped.
`filled` puts them back: the encoder kept its 60 a second through every gap, so the pictures are known by number, not by
time. MADE UP is how the first ones came: `together` of them at once at the end of a hole that long, as in the 21 gaps
with a hole right before them.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data', 'u186_gaps.csv')
PICK_S, SEND_S, SEND_BPS, DECODE_S, RECV_CAP = 0.00065, 0.0004, 500e6, 0.0034, 16
P_BYTES, KEY_BYTES = 40_000, 450_000


def recorded():
    """{run: [(t in s, bytes, key)]}, as sent."""
    runs = {}
    with open(DATA, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            runs.setdefault(r['run'], []).append((int(r['t_us']) / 1e6, int(r['bytes']), r['key'] == '1'))
    return runs


def filled(rows, fps=60, together=4):
    """(rows with the dropped pictures of the one gap put back, time the burst came)."""
    i = max(range(1, len(rows)), key=lambda k: rows[k][0] - rows[k - 1][0])
    a, b = rows[i - 1][0], rows[i][0]
    assert rows[i][2], 'every recorded gap ends on a key picture'
    n = round((b - a) * fps) - 1
    size = sorted(r[1] for r in rows if not r[2])[len(rows) // 2]
    step = (b - a) / (n + 1)
    burst = a + together * step
    lost = [(max(a + k * step, burst), size, False) for k in range(1, n + 1)]
    return rows[:i] + lost + rows[i:], burst


def steady(fps, seconds, phase=0.0, key_s=1.0):
    """Pictures at `fps`, a key every key_s, the first key `phase` s before the start of the time."""
    every = round(fps * key_s)
    first = round(phase * fps)
    return [(k / fps, KEY_BYTES if (k + first) % every == 0 or k == 0 else P_BYTES, (k + first) % every == 0 or k == 0)
            for k in range(round(fps * seconds))]


def with_hole(rows, at, hole, together):
    """A hole of `hole` s in the capture at `at`, then `together` pictures at once (the owed ones), then as before. The
    owed pictures the hole had room for and `together` leaves out were never made."""
    inside = [r for r in rows if at < r[0] <= at + hole]
    keep = inside[-together:]
    more = [r for r in rows if r[0] > at + hole][:max(0, together - len(keep))]
    burst = [(at + hole, r[1], r[2]) for r in keep + more]
    return [r for r in rows if r[0] <= at] + burst + [r for r in rows if r[0] > at + hole][len(more):]


def replay(e, rows, fps, stall=None, send_s=None):
    """rows through e.FreshQueue(fps) and the models -> [(shown at, read at)] of the pictures shown, and the queue.
    stall = (from, to): the link takes nothing. send_s(t, size): another link."""
    q = e.FreshQueue(fps, 1, clock=lambda: 0.0)
    sent, t, i, longest = [], 0.0, 0, 0.0

    def send(t, size):
        if stall is not None and stall[0] <= t < stall[1]:
            t = stall[1]
        end = t + (send_s(t, size) if send_s is not None else SEND_S + size / SEND_BPS)
        return end + stall[1] - stall[0] if stall is not None and t < stall[0] < end else end

    while i < len(rows) or q.items:
        if not q.items:
            t = max(t, rows[i][0] + PICK_S)
        while i < len(rows) and rows[i][0] <= t:
            q.put(rows[i], rows[i][2], t=rows[i][0])
            i += 1
        got = q.pick(t)
        if got is not None:
            longest = max(longest, t - got[0][0])
            t = send(t, got[0][1])
            sent.append((t, got[0]))
            if not q.items:
                q.pick(t)                       # the sender asks again at once and then waits
    q.longest_wait = longest
    return receiver(sent), q


def receiver(sent):
    shown, waiting, need_key, free = [], [], True, 0.0

    def run(until):
        nonlocal free
        while waiting and max(free, waiting[0][0]) + DECODE_S <= until:
            at, row = waiting.pop(0)
            free = max(free, at) + DECODE_S
            shown.append((free, row[0]))
    for at, row in sent:
        run(at)
        if need_key and not row[2]:
            continue
        need_key = False
        if row[2] and len(waiting) > 1:
            waiting.clear()
        if len(waiting) >= RECV_CAP:
            waiting.clear()
            need_key = True
            continue
        waiting.append((at, row))
    run(float('inf'))
    return shown


def measure(shown, fps, event):
    """From the event's end (the burst came, the link takes data again): (longest time without a new picture around it,
    age of the oldest picture shown after it, time until every picture shown is at most 2 periods old), all in ms."""
    gaps = [(b[0] - a[0]) for a, b in zip(shown, shown[1:]) if b[0] >= event - 1e-9]
    after = [(t, t - read) for t, read in shown if t >= event]
    normal = 2.0 / fps
    late = [k for k, (_t, age) in enumerate(after) if age > normal]
    back = after[late[-1] + 1][0] if late and late[-1] + 1 < len(after) else after[0][0]
    return max(gaps) * 1e3, max(age for _t, age in after) * 1e3, (back - event) * 1e3


PHASES = (0.05, 0.25, 0.5, 0.75, 0.95)          # how long before the event the last key picture came
HOLES = ((0.064, 4), (0.100, 6), (0.150, 8), (0.250, 8))
STALLS = (0.3, 1.0, 3.0)


def bursts(e, fps, hole, together):
    """measure() for every phase of the key pictures."""
    out = []
    for phase in PHASES:
        rows = with_hole(steady(fps, 4.0, phase), 1.0, hole, together)
        out.append(measure(replay(e, rows, fps)[0], fps, 1.0 + hole))
    return out


def stalls(e, fps, length):
    out = []
    for phase in PHASES:
        rows = steady(fps, 3.5 + length, phase)
        out.append(measure(replay(e, rows, fps, stall=(1.0, 1.0 + length))[0], fps, 1.0 + length))
    return out


def recorded_gap(e, name, rows, together=4):
    full, burst = filled(rows, together=together)
    return measure(replay(e, full, 60)[0], 60, burst)


def load_old(ref):
    """eyepiece_pc of another commit, with this tree's modules around it."""
    import importlib.util
    import subprocess
    import tempfile
    root = os.path.dirname(HERE)
    src = subprocess.run(['git', '-C', root, 'show', ref + ':eyepiece-pc/eyepiece_pc.py'], capture_output=True,
                         check=True).stdout
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'eyepiece_pc_old.py')
        with open(path, 'wb') as f:
            f.write(src)
        spec = importlib.util.spec_from_file_location('eyepiece_pc_old', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


def worst(rows):
    return tuple(max(r[k] for r in rows) for k in range(3))


def main():
    root = os.path.dirname(HERE)
    sys.path[:0] = [os.path.join(root, 'eyepiece-pc'), root]
    import eyepiece_pc
    old = load_old(sys.argv[sys.argv.index('--old') + 1] if '--old' in sys.argv else 'c1ffce3d')
    print('%-34s | old: freeze, oldest shown, normal after | new (ms)' % '')
    rows = [('%s, 4 together' % n, recorded_gap(old, n, r), recorded_gap(eyepiece_pc, n, r))
            for n, r in recorded().items()]
    rows += [('%d fps, hole %d ms, %d together' % (f, h * 1e3, k), worst(bursts(old, f, h, k)),
              worst(bursts(eyepiece_pc, f, h, k))) for f in (60, 100) for h, k in HOLES]
    rows += [('%d fps, link stalls %.2f s' % (f, s), worst(stalls(old, f, s)), worst(stalls(eyepiece_pc, f, s)))
             for f in (60, 100) for s in (0.06,) + STALLS]
    for name, a, b in rows:
        print('%-34s | %5.0f %5.0f %5.0f | %5.0f %5.0f %5.0f' % ((name,) + a + b))


if __name__ == '__main__':
    main()
