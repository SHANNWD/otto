"""One private DT-5 witness. No remote consumer write or generic owner override."""
from hashlib import sha256
import json
import re
from pathlib import Path
import subprocess
import tomllib

from otto.dispatch_workspace import _git

REPO = "banodoco/astrid-dev"
TRIAL = dict(owner=7653065956, source="0045114aa9779c25bbe49dbef91831e22ad44f1d",
             wheel_sha256="f546d4897389a7908b183a6f5e77061bc0a975246a3202fc72b94c73cc55c04d")
_DECISION = "f6c337e0a387fd83679b2e52c221a24d111edf8ca4743b60cfb69a160c2ba804"
_PLAN = "03c0903fb3b892e47d83d04a2fc92f0dc934dc4a"
FILES = {"otto.toml", "scripts/otto_dev.py", "scripts/test_dev_transitions.py",
         "transitions/task-claim.toml", "transitions/task-close.toml", "transitions/task-accept.toml"}


# First worker proof only. The dispatcher still owns the full card acceptance.
PROBES = tuple("test_dev_transitions.DevWorkflowTransitionsTests." + name for name in (
    "test_a_card_closed_by_accept_frees_the_card_that_depends_on_it",
    "test_accept_closes_a_two_repository_card_with_one_ready_proof_per_repository",
    "test_close_short_form_with_an_actions_run_on_the_merge",
))
PROOF = """import sys, unittest
sys.path[:0] = ['scripts', '.']
suite = unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:])
r = unittest.TextTestRunner(failfast=True).run(suite)
sys.exit(0 if r.testsRun == len(sys.argv)-1 and not r.skipped and r.wasSuccessful() else 1)
"""


def validate(p):
    if (p["project"], p["row"]) == ("declared-transitions", "DT-5"):
        if (p.get("trial") != TRIAL or p["branch"] != "main" or p["route"] != "N"
                or set(p["paths"]) != FILES or p["tests"] != list(PROBES)):
            raise ValueError("DT-5 requires the exact private trial, file set and proof")
    elif "trial" in p:
        raise ValueError("foreign trial")


def verify_decision(comment):
    if (comment["id"] != TRIAL["owner"] or comment["user"]["login"] != "peteromallet"
            or comment["issue_url"] != "https://api.github.com/repos/banodoco/otto/issues/174"
            or comment["created_at"] != comment["updated_at"]
            or sha256(comment["body"].encode()).hexdigest() != _DECISION):
        raise ValueError("unverified or changed DT-5 owner receipt")


def runtime(coord):
    return coord.parent / "switch/dt5-proof/runtime/bin/python"


def checked_tip(refs, base, *, started, trial_unchanged=None):
    """Only proof of the already-dispatched private witness can outlive a ref change.

    Before start, a moved main is accepted only when ``trial_unchanged(base, tip)``
    proves the base is an ancestor of the tip and no trial file changed between them.
    """
    match = re.fullmatch(r"([0-9a-f]{40})\s+refs/heads/main\n?", refs)
    if not match:
        raise ValueError("Astrid main moved or conflicting task branch")
    tip = match[1]
    if tip != base and not started and not (trial_unchanged and trial_unchanged(base, tip)):
        raise ValueError("Astrid main moved or conflicting task branch")
    return tip


def trial_files_unchanged(compare):
    """Read a GitHub compare of base...tip: base is an ancestor, no trial file touched."""
    files = compare.get("files")
    if (compare.get("status") not in ("ahead", "identical") or compare.get("behind_by")
            or files is None or len(files) >= 300):
        return False  # diverged, or a truncated file list cannot prove the trial unchanged
    return not any({f.get("filename"), f.get("previous_filename")} & FILES for f in files)


def verify_source(coord, p, branch, *, started=False):
    """Check current Astrid tip and exact local installation at each custody boundary."""
    validate(p)
    root = runtime(coord).parents[2]
    wheel = root / "wheels/banodoco_otto-0.5.0-py3-none-any.whl"
    if sha256(wheel.read_bytes()).hexdigest() != TRIAL["wheel_sha256"]:
        raise ValueError("wrong trial wheel")
    # Verify installed package bytes, including modules the normal wheel lacks.
    subprocess.run([runtime(coord), "-I", "-B", "-c", """
from pathlib import Path
import otto, sys, zipfile
base = Path(sys.prefix) / 'lib' / ('python%d.%d' % sys.version_info[:2]) / 'site-packages'
if Path(otto.__file__) != base/'otto/__init__.py':
    raise ValueError('wrong Otto installation')
with zipfile.ZipFile(sys.argv[1]) as z:
    files = {f for f in z.namelist() if f.startswith('otto/') and not f.endswith('/')}
    if not files or any((base/f).read_bytes() != z.read(f) for f in files):
        raise ValueError('changed trial installation')
    if any(str(f.relative_to(base)) not in files for f in (base/'otto').rglob('*.py')):
        raise ValueError('unexpected Otto module')
""", wheel], check=True, timeout=20)
    repo = coord.parent / "switch/dt5/source.git"
    url = f"https://github.com/{REPO}.git"
    if (_git(repo, "remote", "get-url", "origin") != url or
            _git(repo, "rev-parse", "refs/heads/main") != p["base"]):
        raise ValueError("refresh private Astrid input and packet before reserving")
    refs = subprocess.check_output(["git", "ls-remote", "--heads", url, "refs/heads/main",
                                    "refs/heads/" + branch], cwd=repo, text=True, timeout=30)
    def unchanged(base, tip):
        return trial_files_unchanged(json.loads(subprocess.check_output(
            ["gh", "api", "--hostname", "github.com", "--method", "GET",
             f"repos/{REPO}/compare/{base}...{tip}"], cwd=repo, timeout=30)))
    tip = checked_tip(refs, p["base"], started=started, trial_unchanged=unchanged)
    data = json.loads(subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", "--method", "GET", "-f", "per_page=1",
         f"repos/{REPO}/compare/{_PLAN}...{p['base']}"], cwd=repo, timeout=30))
    if data["behind_by"] or data["merge_base_commit"]["sha"] != _PLAN:
        raise ValueError("Plan 117 ancestry missing")
    return repo, tip


def check_delta(root: Path, base: str, head: str):
    """The trial can only amend transition settings, never the consumer pin."""
    def config(commit):
        data = tomllib.loads(_git(root, "show", commit + ":otto.toml"))
        data.pop("transitions", None)
        return data

    _git(root, "merge-base", "--is-ancestor", base, head)
    original = config(base)
    for commit in _git(root, "rev-list", base + ".." + head).splitlines():
        changed = _git(root, "diff", "--no-renames", "--name-only", "-z", base, commit)
        if set(changed.split("\0")) - {""} - FILES or config(commit) != original:
            raise ValueError("non-trial change or changed consumer pin")
        for line in _git(root, "ls-tree", commit, "--", *sorted(FILES)).splitlines():
            if line.split(" ", 1)[0] not in ("100644", "100755"):
                raise ValueError("trial requires ordinary files")
