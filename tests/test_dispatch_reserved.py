"""Externally reserved work uses Otto's real local custody, CLI gate and proof."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from otto.dispatch_reserved import HandoffIndex, Reservation, ReservedDispatch
from otto.dispatch_workers import (HandoffError, Permit, Proof, dispatch_pass,
                                   enable_handoffs, inspect_handoffs, run_cli)
from otto.dispatch_workspace import WorkspaceError
from test_dispatch_workspace import commit, git, python


WRITE = python("""
from pathlib import Path
import subprocess
Path("src").mkdir()
Path("src/file").write_text("ok")
subprocess.run(["git", "add", "src/file"], check=True)
subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=t@example.org",
                "commit", "-qm", "author"], check=True)
""")
CHECK = python("""
from pathlib import Path
import subprocess
assert Path("src/file").read_text() == "ok"
assert subprocess.run(["git", "symbolic-ref", "-q", "HEAD"]).returncode == 1
""")


class ReservedWorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir()
        git(self.source, "init", "-q", "-b", "main")
        self.base = commit(self.source, "base", "base")
        self.index = self.root / "coordinator.sqlite3"
        sqlite3.connect(self.index).close()
        self.store = HandoffIndex(self.index)
        enable_handoffs(self.store)
        self.reservation = Reservation("run-a", "task:alpha/A", "lane:one", "X",
                                       "repo/sample", self.base, "grant-a", "receipt-a")
        self.permit = Permit(self.source, "main", "task/alpha/A", ("src",), CHECK, "local-v1")
        self.pids = []

    def job(self, *, grant=None, permit=None, verify=lambda *_: True, limit=2):
        return ReservedDispatch(HandoffIndex(self.index), grant or self.reservation,
                                permit=permit or self.permit, verify=verify,
                                scratch=self.root, limit=limit)

    def serve(self, job, *, worker=WRITE, reply=None, agent="worker"):
        def started(take, pid):
            os.kill(pid, 0)
            self.pids.append(pid)
            return "launch-" + agent

        def route(current):
            return run_cli(current, agent, worker, started=started, timeout=30,
                           env={"PATH": os.environ["PATH"], "HOME": str(self.root),
                                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull},
                           reply=reply or (lambda take: (git(take.workspace.path, "rev-parse", "HEAD"),
                                                         "reply-a")))

        result, = dispatch_pass("lane:one", [job], routes={"X": route}, parallelism=1)
        return result

    def row(self):
        row, = inspect_handoffs(self.store)
        return row

    def test_isolated_cli_exact_proof_replay_and_confirmed_release(self):
        job = self.job()
        result = self.serve(job)
        self.assertIsNone(result.attention)
        proof = result.result
        self.assertIsInstance(proof, Proof)
        self.assertEqual(proof.head, git(job.path, "rev-parse", "HEAD"))
        self.assertNotEqual(proof.head, self.base)
        self.assertEqual(self.row()["phase"], "proved")
        self.assertEqual(git(self.source, "rev-parse", "HEAD"), self.base)
        self.assertFalse((self.source / "src/file").exists())
        reopened = self.job()
        self.assertEqual(reopened.prove("worker", proof.head, "reply-a"), proof)
        with self.assertRaises(HandoffError):
            reopened.prove("worker", self.base, "reply-a")
        with self.assertRaises(HandoffError):
            reopened.settle("worker", confirm_release=lambda *_: None)
        with self.assertRaises(HandoffError):
            self.job(permit=replace(self.permit, policy="changed")).settle(
                "worker", confirm_release=lambda *_: "release-a")
        self.assertEqual(self.row()["phase"], "proved")
        reopened.settle("worker", confirm_release=lambda grant, row:
                        "release-a" if grant == self.reservation and row["head"] == proof.head else None)
        self.assertEqual(self.row()["phase"], "closed")
        self.assertEqual(self.row()["recovery"], "release-a")
        with self.assertRaises(HandoffError):
            self.job().take("another")
        self.assertEqual(len(self.pids), 1)

    def test_independent_local_proof_binds_current_reservation_and_keeps_custody(self):
        job = self.job()
        proof = self.serve(job).result
        original = self.row()
        mirror = self.root / "mirror"
        git(self.root, "clone", "--bare", "--no-local", str(self.source), str(mirror))
        branch = self.permit.task_branch
        git(mirror, "fetch", str(job.path), f"refs/heads/{branch}:refs/heads/{branch}")
        evidence = self.job().verify_local("worker", proof, source=mirror)
        self.assertEqual((evidence.head, evidence.command_digest), (proof.head, proof.command_digest))
        with self.assertRaises(HandoffError):
            job.verify_local("worker", replace(proof, reply="other"), source=mirror)
        with self.assertRaises(HandoffError):
            self.job(permit=replace(self.permit, proof=WRITE)).verify_local("worker", proof, source=mirror)
        reads = iter([True, False])
        with self.assertRaises(HandoffError):
            self.job(verify=lambda *_: next(reads)).verify_local("worker", proof, source=mirror)
        self.assertEqual(self.row(), original)
        self.assertEqual(len(self.pids), 1)
        job.settle("worker", confirm_release=lambda *_: "release-a")
        with self.assertRaises(HandoffError):
            job.verify_local("worker", proof, source=mirror)

    def test_refused_grant_and_revocation_at_gate(self):
        refused = self.serve(self.job(verify=lambda *_: False))
        self.assertIsInstance(refused.attention, HandoffError)
        self.assertEqual(inspect_handoffs(self.store), ())
        self.assertFalse(self.pids)
        job = self.job(verify=lambda grant, permit, launch: launch is None)
        self.assertIsInstance(self.serve(job).attention, HandoffError)
        self.assertEqual(len(self.pids), 1)
        self.assertEqual(self.row()["phase"], "taken")
        self.assertFalse((job.path / "src/file").exists())

    def test_lost_reply_keeps_exclusive_hold_until_original_proof(self):
        def lost(take):
            raise TimeoutError("lost reply")
        self.assertIsInstance(self.serve(self.job(), reply=lost).attention, TimeoutError)
        self.assertEqual(self.row()["phase"], "active")
        same = self.job()
        self.assertIsInstance(self.serve(same, agent="duplicate").attention, HandoffError)
        self.assertEqual(len(self.pids), 1)
        head = git(same.path, "rev-parse", "HEAD")
        self.assertEqual(same.prove("worker", head, "recovered-reply").head, head)

    def test_interrupted_child_remains_fenced(self):
        outcome = self.serve(self.job(), worker=python("import os; os._exit(7)"))
        self.assertIsInstance(outcome.attention, HandoffError)
        self.assertIn("exit 7", str(outcome.attention))
        self.assertEqual(self.row()["phase"], "active")
        with self.assertRaises(HandoffError):
            self.job().take("replacement")
        with self.assertRaises(HandoffError):
            self.job().settle("worker", confirm_release=lambda *_: "unproved")

    def test_exited_author_needs_external_release_and_only_one_parent_can_close(self):
        outcome = self.serve(self.job(), worker=python("import os; os._exit(1)"))
        self.assertIsInstance(outcome.attention, HandoffError)
        row = self.row()
        self.assertEqual(row["phase"], "active")
        self.assertFalse(row["head"])
        stopped = lambda current: "stop-a" if current == row else None
        with self.assertRaises(HandoffError):
            self.job().reconcile("worker", observe_stopped=stopped)
        self.assertEqual(self.row(), row)
        barrier = Barrier(2, timeout=10)

        def released(choice, current):
            self.assertEqual((choice, current), (self.reservation, row))
            barrier.wait()
            return "release-a"

        def close(_):
            try:
                self.job().reconcile("worker", observe_stopped=stopped, confirm_release=released)
            except HandoffError:
                return False
            return True

        with ThreadPoolExecutor(2) as parents:
            self.assertCountEqual(parents.map(close, range(2)), [True, False])
        self.assertEqual(self.row()["phase"], "closed")
        self.assertEqual(json.loads(self.row()["recovery"])["release"], "release-a")
        with self.assertRaises(HandoffError):
            self.job().take("replacement")
        self.assertEqual(len(self.pids), 1)

    def interrupted_proof(self):
        with patch("otto.dispatch_workspace.Workspace.prove", side_effect=InterruptedError):
            self.assertIsInstance(self.serve(self.job()).attention, InterruptedError)
        self.assertEqual(self.row()["phase"], "testing")
        return self.row()

    def test_interrupted_proof_requires_current_authority_and_exact_reply(self):
        row = self.interrupted_proof()
        reopened = self.job()
        stopped = lambda current: "stop-a" if current == row else None
        for job, observe in ((reopened, lambda _: None), (self.job(verify=lambda *_: False), stopped),
                             (self.job(permit=replace(self.permit, policy="changed")), stopped),
                             (self.job(grant=replace(self.reservation, receipt="other")), stopped)):
            with self.assertRaises(HandoffError):
                job.reconcile("worker", observe_stopped=observe)
            self.assertEqual(self.row(), row)
        reopened.reconcile("worker", observe_stopped=stopped)
        self.assertEqual(json.loads(self.row()["recovery"])["stop"], "stop-a")
        with self.assertRaises(HandoffError):
            reopened.take("replacement")
        for head, reply in ((self.base, row["reply"]), (row["head"], "substitute")):
            with self.assertRaises(HandoffError):
                reopened.prove("worker", head, reply)
        proof = reopened.prove("worker", row["head"], row["reply"])
        self.assertEqual(proof.head, row["head"])
        self.assertEqual(len(self.pids), 1)

    def test_stale_stop_cannot_reopen_a_second_interruption(self):
        row = self.interrupted_proof()
        job = self.job()

        def competing_recovery(_):
            job.reconcile("worker", observe_stopped=lambda _: "stop-b")
            with patch("otto.dispatch_workspace.Workspace.prove", side_effect=InterruptedError):
                with self.assertRaises(InterruptedError):
                    job.prove("worker", row["head"], row["reply"])
            return "stop-a"

        with self.assertRaisesRegex(HandoffError, "changed"):
            self.job().reconcile("worker", observe_stopped=competing_recovery)
        self.assertEqual(self.row()["phase"], "testing")
        self.assertEqual(json.loads(self.row()["recovery"])["stop"], "stop-b")

    def test_unproved_hold_retires_only_after_stop_and_external_release(self):
        job = self.job(limit=1)
        job.take("worker")
        row = self.row()
        stopped = lambda current: "stop-a" if current == row else None
        released = lambda choice, current: "release-a" if (choice, current) == (self.reservation, row) else None
        for observe, confirm in ((stopped, None), (lambda _: None, released), (stopped, lambda *_: None)):
            with self.assertRaises(HandoffError):
                job.reconcile("worker", observe_stopped=observe, confirm_release=confirm)
            self.assertEqual(self.row(), row)
        self.job(limit=1).reconcile("worker", observe_stopped=stopped, confirm_release=released)
        self.assertEqual(self.row()["phase"], "closed")
        self.assertEqual(json.loads(self.row()["recovery"])["release"], "release-a")
        with self.assertRaises(HandoffError):
            job.take("replacement")
        other = replace(self.reservation, grant="grant-b", receipt="receipt-b", task="task:beta/B")
        self.job(grant=other, limit=1).take("second")

    def test_unrelated_commit_cannot_be_substituted(self):
        outcome = self.serve(self.job(), reply=lambda take: (self.base, "wrong-id"))
        self.assertIsInstance(outcome.attention, WorkspaceError)
        self.assertEqual(self.row()["phase"], "testing")

    def test_base_moves_between_take_and_activation(self):
        job = self.job()
        job.take("worker")
        commit(self.source, "new", "moved")
        with self.assertRaisesRegex(WorkspaceError, "base moved"):
            job.activate("worker", "stale")
        self.assertEqual(self.row()["phase"], "taken")
        self.assertIsNone(self.row()["launch"])

    def test_competing_parents_share_one_take(self):
        gate = Barrier(2)

        def parent(agent):
            job = self.job()
            gate.wait(timeout=20)
            try:
                return job.take(agent)
            except HandoffError:
                return None

        with ThreadPoolExecutor(2) as pool:
            take, = filter(None, pool.map(parent, ["author-a", "author-b"]))
        self.assertEqual(self.row()["agent"], take.agent)

    def test_distinct_reservations_cannot_overlap_or_exceed_capacity(self):
        self.job(limit=1).take("first")
        other = replace(self.reservation, grant="grant-b", receipt="receipt-b", task="task:beta/B")
        permit = replace(self.permit, task_branch="task/beta/B", paths=("docs",))
        with self.assertRaisesRegex(HandoffError, "limit"):
            self.job(grant=other, permit=permit, limit=1).take("second")
        self.assertEqual(self.row()["agent"], "first")

    def test_nested_path_and_branch_conflicts(self):
        self.job().take("first")
        other = replace(self.reservation, grant="grant-b", receipt="receipt-b", task="task:beta/B")
        for branch, path in (("task/beta/B", "src"), ("task/beta/B", "src/file"),
                             ("task/alpha/A", "docs")):
            permit = replace(self.permit, task_branch=branch, paths=(path,))
            with self.assertRaisesRegex(HandoffError, "branch or path"):
                self.job(grant=other, permit=permit).take("second")
        self.assertEqual(self.row()["agent"], "first")

    def test_foreign_lane_rejected_before_route(self):
        with self.assertRaises(HandoffError):
            dispatch_pass("lane:elsewhere", [self.job()], routes={"X": self.fail}, parallelism=1)
        self.assertEqual(inspect_handoffs(self.store), ())
