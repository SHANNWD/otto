"""Local Otto development adapter for the existing three dispatcher sessions."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path[:0] = [str(HERE / "lib"), str(HERE)]

from otto.dispatch_reserved import HandoffIndex, Reservation, ReservedDispatch
from otto.dispatch_workers import Permit, dispatch_pass, inspect_handoffs, run_cli
from otto.dispatch_workspace import _git
from scripts.dispatcher_guard import guard
from scripts.lane_checkpoint import LANES
from scripts.otto_dev_eligibility import eligible
from scripts.otto_dev_grant import verify_grant, _comment, _ORCHESTRATORS
from scripts.otto_dev_routes import author_command, commit_reply
from scripts.otto_dev_status import observe, _SCOPES

RUN = "otto-organisations-2026-12"
REPO = "banodoco/otto"
TEST = """import sys, unittest
sys.path[:0] = ['tests', '.']
suite = unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:])
r = unittest.TextTestRunner().run(suite)
sys.exit(0 if r.testsRun > len(r.skipped) and r.wasSuccessful() else 1)
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def packet(raw, role):
    p = json.loads(raw)
    require(set(p) == {"project", "row", "route", "branch", "base", "paths", "tests", "prompt"}
            and p["project"] in LANES[role][1]
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", p["row"])
            and p["row"] not in ("R", "RS1") and p["route"] in ("N", "X", "S")
            and p["branch"] in ("main", "project/" + p["project"])
            and re.fullmatch("[a-f0-9]{40}", p["base"])
            and isinstance(p["prompt"], str) and p["prompt"].strip(), "invalid packet")
    for field, regex in (("paths", r"[\w./-]+"), ("tests", r"test_\w+(?:\.\w+)*")):
        items = p[field]
        require(isinstance(items, list) and items and len(set(items)) == len(items)
                and all(re.fullmatch(regex, s) and not {"", ".", "..", ".git"}.intersection(
                    s.lower().split("/")) for s in items), "invalid " + field)
    return p, sha256(raw).hexdigest()


def read_comment(number):
    require(type(number) is int and number > 0, "missing receipt ID")
    row = json.loads(subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", f"repos/{REPO}/issues/comments/{number}"],
        text=True, timeout=25))
    require(row["id"] == number, "comment ID mismatch")
    return row


def remote_refs(coord, base, task_branch):
    require(_git(coord, "remote", "get-url", "origin") == f"https://github.com/{REPO}.git"
            and not _git(coord, "status", "--porcelain"), "wrong or dirty coordinator")
    refs = subprocess.check_output(
        ["git", "ls-remote", "--heads", "origin", "refs/heads/main", "refs/heads/" + base,
         "refs/heads/" + task_branch], cwd=coord, text=True, timeout=30)
    return {k.removeprefix("refs/heads/"): v for v, k in map(str.split, refs.splitlines())}


def current(coord, p, task_branch):
    base = p["branch"]
    tips = remote_refs(coord, base, task_branch)
    require(tips.get("main") == _git(coord, "rev-parse", "HEAD") ==
            _git(coord, "rev-parse", "origin/main") and tips.get(base) == p["base"] ==
            _git(coord, "rev-parse", "refs/remotes/origin/" + base)
            and task_branch not in tips, "stale coordinator, moving base or existing task branch")
    for path in p["paths"]:
        require(_git(coord, "ls-tree", p["base"], "--", path).split(" ", 1)[0]
                in ("", "100644", "100755"), "expected exact ordinary file paths")


def checkpoint(coord, args, p):
    result = subprocess.run(
        [sys.executable, "-B", "scripts/lane_checkpoint.py", args.role, "launch",
         "--project", p["project"], "--row", p["row"], "--state-dir", str(args.state_dir),
         "--session", args.session, "--pid", str(args.pid), "--generation", str(args.generation),
         "--seen", *args.seen], cwd=coord, text=True, capture_output=True, timeout=90)
    require(not result.returncode and json.loads(result.stdout)["current"] is True,
            result.stdout.strip() or "stale checkpoint")


def execute(args, cfg, store, coord):
    raw = args.packet.read_bytes()
    p, digest = packet(raw, args.role)
    lane, projects = LANES[args.role]
    board = projects[p["project"]]
    agent = f"{args.session}-{args.reserve}"
    branch = "task/" + p["project"] + "/" + p["row"]
    root = args.state_dir / f"author-{args.reserve}"
    choice = Reservation(RUN, "task:" + branch[5:], "lane:" + _SCOPES[lane][1], p["route"],
                         REPO, p["base"], f"go-{args.go}", f"reserve-{args.reserve}")
    grant = Permit(root / "source", p["branch"], branch, tuple(p["paths"]),
                   (sys.executable, "-I", "-B", "-c", TEST, *p["tests"]),
                   cfg["revision"] + "-" + digest)

    def authority():
        guard(args)
        go, reserve = read_comment(args.go), read_comment(args.reserve)
        verify_grant(go, reserve, board=board, role=args.role, session=args.session,
                     task=p["row"], route=p["route"], base=p["base"], packet=digest)
        return reserve

    def verify(_choice, _grant, launch):
        authority()
        current(coord, p, branch)
        eligible(coord, args.role, p["project"], p["row"], p["route"])
        if not any(r["operation"] == choice.grant and r["launch"] for r in inspect_handoffs(store)):
            require(f"{board}={args.reserve}" in args.seen, "reservation must be latest on project")
            checkpoint(coord, args, p)
        return True

    job = ReservedDispatch(store, choice, permit=grant, verify=verify,
                           scratch=args.state_dir, limit=cfg["limit"])
    if args.operation == "settle":
        reserve = authority()
        event = read_comment(args.release)
        fields, when = _comment(event, board)
        expected = dict(run=RUN, type="RELEASE", task=p["row"], route=p["route"], base=p["base"],
                        packet_sha256=digest, reply_to=reserve["html_url"], to=_ORCHESTRATORS[args.role][0],
                        from_session=args.session, **{"from": args.role})
        require(all(fields.get(k) == v for k, v in expected.items())
                and when > _comment(reserve, board)[1], "wrong release")
        require(choice.task not in observe(coord, args.role)["open_tasks"], "task still open")

        def released(_, row):
            require(f"Head {row['head']}" in event["body"].splitlines(), "wrong head")
            _git(coord, "merge-base", "--is-ancestor", row["head"], "origin/" + p["branch"])
            return event["html_url"]

        job.settle(agent, confirm_release=released)
        return dict(closed=choice.task, release=event["html_url"])

    verify(choice, grant, None)
    root.mkdir(mode=0o700)
    (root / "packet.json").write_bytes(raw)
    prompt = root / "prompt"
    prompt.write_text("Otto dev author. Work only in this checkout on " + choice.task +
                      ". No push, publish, review, other worker, live post or production action. "
                      "Only change these files: " + json.dumps(p["paths"]) + "\n" + p["prompt"])
    argv = author_command(p["route"], now=datetime.now(timezone.utc), prompt_file=prompt)
    _git(root, "init", "--bare", "--template=", "source")
    _git(grant.source, "fetch", "--no-tags", "--", str(coord),
         f"refs/remotes/origin/{p['branch']}:refs/heads/{p['branch']}")

    def started(take, pid):
        os.kill(pid, 0)
        return f"{agent}-pid-{pid}"

    def reply(take):
        head = commit_reply(take.workspace.path, paths=grant.paths, task=choice.task)
        changed = _git(take.workspace.path, "log", "--name-only", "--no-renames", "--format=",
                       "--diff-merges=first-parent", "-z", p["base"] + ".." + head)
        require(set(changed.split("\0")) - {""} <= set(grant.paths), "not an exact file change")
        return head, f"local-{args.reserve}-{head}"

    def run(bound):
        return run_cli(bound, agent, argv, started=started, timeout=3600, reply=reply,
                       env={k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG")
                            if k in os.environ})

    outcome, = dispatch_pass(choice.lane, [job], routes={p["route"]: run}, parallelism=1)
    if outcome.attention:
        raise outcome.attention
    return dict(proof=asdict(outcome.result), workspace=str(job.path))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("operation", choices=("status", "packet", "launch", "settle", "journal"))
    parser.add_argument("--role", required=True, choices=LANES)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--session")
    for key in ("go", "reserve", "release", "pid", "generation"):
        parser.add_argument("--" + key, type=int)
    parser.add_argument("--seen", nargs=3)
    args = parser.parse_args()
    if args.operation == "packet":
        p, digest = packet(args.packet.read_bytes(), args.role)
        coord = Path(json.loads((HERE / "host.json").read_text())["root"]) / "otto"
        eligible(coord, args.role, p["project"], p["row"], p["route"])
        current(coord, p, "task/" + p["project"] + "/" + p["row"])
        author_command(p["route"], now=datetime.now(timezone.utc))
        return {"packet_sha256": digest}
    cfg = json.loads((HERE / "host.json").read_text())
    root = Path(cfg["root"])
    args.state_dir = root / "control"
    store = HandoffIndex(args.state_dir / "author-handoffs.sqlite3")
    require(list(store.binding[1:]) == cfg["index"], "unexpected handoff index")
    rows = inspect_handoffs(store)
    if args.operation == "journal":
        return {"handoffs": rows}
    coord = root / "otto"
    if args.operation == "status":
        args.action = "status"
        binding = guard(args)
        args.action = "check"
        args.pid, args.session, args.generation = (binding[k] for k in ("pid", "session", "generation"))
        guard(args)
        return {**observe(coord, args.role), "binding": binding, "revision": cfg["revision"],
                "shared_unsettled": [r for r in rows if r["phase"] != "closed"]}
    require((args.state_dir / "otto-current").resolve(strict=True) == HERE, "superseded bridge")
    args.action = "check"
    return execute(args, cfg, store, coord)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), sort_keys=True))
    except Exception as exc:
        sys.exit(f"Hold and reconcile the same reservation: {exc}")
