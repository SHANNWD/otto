"""Otto dev's local author route policy. No review or recovery authority.

Resolve commands on the trusted dispatcher host. Run in Otto's isolated clone
with a minimal host environment, retaining both output streams locally. The
dispatcher owns the commit if the sandbox protects .git, and always owns push.
"""

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys


# 15 December 2026, 23:59 Pacific. Refuse starts at the boundary.
META_STOP = datetime(2026, 12, 16, 7, 59, tzinfo=timezone.utc)
VERSIONS = {"codex": "codex-cli 0.177.1", "muse": "Muse Code 1.4.28 (1.4.28-R10562.1)"}


def _binary(name):
    exe = shutil.which(name)
    if not exe or not Path(exe).is_absolute():
        raise RuntimeError(f"missing absolute {name} executable")
    try:
        version = subprocess.check_output(
            [exe, "--version"], stdin=subprocess.DEVNULL, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(f"cannot verify {name} version") from error
    if version.strip() != VERSIONS[name]:
        raise RuntimeError(f"unexpected {name} version, hold for host verification")
    return exe


# run_cli uses stdin for its own gate. Only after activation, replace that
# descriptor with the verified packet and exec the author under the same PID.
_PACKET = """import hashlib, os, sys, time
path, digest, deadline, *command = sys.argv[1:]
with open(path, 'rb') as packet:
    if hashlib.file_digest(packet, 'sha256').hexdigest() != digest:
        sys.exit('author packet changed')
    packet.seek(0)
    os.dup2(packet.fileno(), 0)
if deadline and time.time() >= float(deadline):
    sys.exit('Meta spending cutoff reached')
os.execv(command[0], command)
"""


def author_command(route: str, *, now: datetime,
                   prompt_file: Path | None = None) -> tuple[str, ...]:
    """Build fresh author argv, reading stdin or a pinned host packet for run_cli."""
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("expected an aware dispatch timestamp")
    if route in ("X", "S"):
        effort = "high" if route == "X" else "xhigh"
        command = (_binary("codex"), "--ask-for-approval", "never", "exec",
                   "--ignore-user-config", "--model", "gpt-6.3-astra",
                   "-c", f'model_reasoning_effort="{effort}"',
                   "--sandbox", "workspace-write", "--json", "-")
    elif route == "N":
        if now >= META_STOP:
            raise ValueError("Meta spending cutoff reached")
        command = (_binary("muse"), "exec", "--provider", "meta", "--model",
                   "muse-ember-1.1", "--contributor-mode", "off", "--workspace", ".",
                   "--worktree", "off", "--max-model-steps", "80",
                   "--prompt-file", "/dev/stdin", "--json")
    else:
        raise ValueError("unsupported ordinary author route")
    if prompt_file is None:
        return command
    path = Path(prompt_file)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ValueError("expected an absolute regular host packet file")
    packet = path.read_bytes()
    if not packet.strip():
        raise ValueError("empty author packet")
    deadline = str(META_STOP.timestamp()) if route == "N" else ""
    return (sys.executable, "-I", "-c", _PACKET, str(path),
            sha256(packet).hexdigest(), deadline, *command)


def commit_reply(workspace: Path, *, paths: tuple[str, ...], task: str) -> str:
    """After exit, commit the author's exact allowed files in its private clone.

    The caller still verifies the resulting history and runs the trusted proof.
    """
    from otto.dispatch_workspace import WorkspaceError, _git

    root = Path(workspace)
    if root.resolve() != root or (root / ".git").is_symlink() or not (root / ".git").is_dir():
        raise WorkspaceError("expected an isolated author clone")
    if not isinstance(paths, tuple) or not paths or any(
            not isinstance(p, str) or any(c in {"", ".", "..", ".git"} for c in p.split("/"))
            for p in paths):
        raise WorkspaceError("expected exact repository-relative files")

    # Reuse the workspace adapter's hook suppression and clean Git environment.
    def git(*args):
        return _git(root, "-c", "core.fsmonitor=false", "--literal-pathspecs", *args)

    head = git("rev-parse", "--verify", "HEAD")
    if any(entry.startswith("S ") or entry[:1].islower()
           for entry in git("ls-files", "-v", "-z").split("\0")):
        raise WorkspaceError("index hides potential work")
    changes = git("status", "--porcelain=v1", "--no-renames", "-z",
                  "--untracked-files=all", "--ignore-submodules=none")
    if not changes:
        return head
    pending = []
    for row in changes.removesuffix("\0").split("\0"):
        name = row[3:]
        if name not in paths or (root / name).is_symlink() or (root / name).is_dir():
            raise WorkspaceError("unexpected author change outside the permitted files")
        if row[1] != " ":
            pending.append(name)
    if pending:
        git("add", "-A", "--", *pending)
    staged = git("diff", "--cached", "--no-renames", "--name-only", "-z")
    if not staged or not set(staged.removesuffix("\0").split("\0")).issubset(paths):
        raise WorkspaceError("unexpected staged author changes")
    git("-c", "user.name=Otto", "-c", "user.email=dispatch@example.invalid",
        "commit", "--no-gpg-sign", "-m", f"Record author work for {task}")
    return git("rev-parse", "--verify", "HEAD")
