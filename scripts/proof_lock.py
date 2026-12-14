"""Run one command under the host's proof lock, the same lock every controller
proof takes (host.json "proof_lock"). Use it for any manual full suite or
baseline on a dispatch host instead of a lock directory:

    python3 scripts/proof_lock.py ~/Documents/Otto-Development/proof.flock -- python -m unittest ...

It waits for the lock (default 120 minutes), then runs the command and
releases the lock when the command exits, whatever its result.
"""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    # An installed controller keeps the otto package in lib/, as
    # otto_dev_dispatch.py does; a checkout keeps it at the root.
    sys.path[:0] = [str(HERE / "lib"), str(HERE)]

from otto.dispatch_workspace import ProofGate, held  # noqa: E402


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--" not in argv:
        sys.exit("usage: proof_lock.py LOCK [--wait-min N] [--min-free-gib N] -- COMMAND ...")
    split = argv.index("--")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("lock", type=Path)
    parser.add_argument("--wait-min", type=float, default=120)
    parser.add_argument("--min-free-gib", type=float, default=0)
    args, command = parser.parse_args(argv[:split]), argv[split + 1:]
    if not command:
        parser.error("expected a command after --")
    gate = ProofGate(args.lock.expanduser(), int(args.min_free_gib * 2**30), args.wait_min * 60)
    with held(gate, Path.cwd()):
        return subprocess.run(command).returncode

if __name__ == "__main__":
    sys.exit(main())
