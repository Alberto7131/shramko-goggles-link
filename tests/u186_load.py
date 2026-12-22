"""Live check of lane 186-bridge-x264: a processor load that begins in the middle of a session and ends by itself.

  python -X utf8 tests/u186_load.py --after 25 --seconds 30 [--procs N]

Start it together with the program. N processes (default: as many as the PC has logical processors) count for --seconds and end
by themselves, also when this one is gone. The run log of the program then has to show the watch's step to a lower rate in the
same connection (docs/wip/186-g8.md, section 3). Developer tool, touches no other program.
"""
import argparse
import os
import subprocess
import sys
import time

BUSY = 'import time\nend = time.monotonic() + %r\nwhile time.monotonic() < end:\n    pass\n'


def load(seconds, procs):
    """-> how many of them ended by themselves."""
    busy = [subprocess.Popen([sys.executable, '-c', BUSY % seconds]) for _ in range(procs)]
    try:
        return sum(p.wait() == 0 for p in busy)
    finally:
        for p in busy:
            if p.poll() is None:
                p.kill()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--after', type=float, default=25)
    p.add_argument('--seconds', type=float, default=30)
    p.add_argument('--procs', type=int, default=os.cpu_count())
    a = p.parse_args(argv)
    if not (0 <= a.after <= 600 and 0 < a.seconds <= 120 and 1 <= a.procs <= 256):
        p.error('--after 0 to 600, --seconds up to 120, --procs 1 to 256')
    time.sleep(a.after)
    print('%s load on: %d processes for %.0f s' % (time.strftime('%H:%M:%S'), a.procs, a.seconds), flush=True)
    done = load(a.seconds, a.procs)
    print('%s load off: %d of %d ended by themselves' % (time.strftime('%H:%M:%S'), done, a.procs), flush=True)


if __name__ == '__main__':
    main()
