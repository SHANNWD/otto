"""Reproduce local verification from existing refs in disposable repositories."""
from dataclasses import FrozenInstanceError, asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from otto.dispatch_capacity import _hash
from otto.dispatch_local import LocalProof, verify_local
from otto.dispatch_workspace import DestinationMoved, WorkspaceError
from test_dispatch_workspace import commit, git, python


class LocalProofTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.marker = root / "proof-cwd"
        self.source = root / "source"
        self.source.mkdir()
        git(self.source, "init", "-q", "-b", "main")
        self.base = commit(self.source, "other", "protected")
        git(self.source, "checkout", "-qb", "task/alpha/A")
        self.head = commit(self.source)
        self.request = dict(repository="fixture/sample", task="task:alpha/A", attempt="run-a",
                            base_branch="main", base=self.base, task_branch="task/alpha/A",
                            head=self.head)

    def test_command_line_prints_only_successful_evidence(self):
        args = [sys.executable, "-m", "otto.dispatch_local", "--source", str(self.source),
                "--path", "src", "--path", "docs"]
        for key, value in self.request.items():
            args.extend(["--" + key.replace("_", "-"), value])

        def run(*command):
            return subprocess.run([*args, *command], capture_output=True, text=True, timeout=30)

        ok = run("--", *self.command("print('test output')"))
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["head"], self.head)
        for failed in (run("--", *python("raise SystemExit(1)")), run(), run("missing-separator")):
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse(failed.stdout)

    def command(self, code=""):
        return python(f"""from pathlib import Path
import os, subprocess
Path({str(self.marker)!r}).write_text(str(Path.cwd()))
{code}
""")

    def verify(self, **changes):
        args = dict(self.request, source=self.source, paths=("src",), argv=self.command())
        return verify_local(**(args | changes))

    def assert_cleaned_up(self):
        directory = Path(self.marker.read_text())
        self.assertNotEqual(directory, self.source)
        self.assertFalse(directory.exists())
        self.marker.unlink()

    def test_exact_detached_proof_and_json_evidence_preserve_dirty_source(self):
        (self.source / "src/file").write_text("unfinished")
        (self.source / "local-only").touch()
        refs = git(self.source, "show-ref")
        argv = self.command(f"""
assert not ({{"PYTHONPATH", "PRIVATE", "GIT_DIR", "GIT_WORK_TREE"}} & os.environ.keys())
assert not Path("local-only").exists()
assert Path("src/file").read_text() == "change"
assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == {self.head!r}
assert subprocess.run(["git", "symbolic-ref", "-q", "HEAD"]).returncode == 1
assert not subprocess.check_output(["git", "status", "--porcelain"])
assert not subprocess.check_output(["git", "remote"])
""")
        with patch.dict(os.environ, GIT_DIR=str(self.source / ".git"), GIT_WORK_TREE=str(self.source),
                        PYTHONPATH=str(self.source), PRIVATE="hidden"):
            proof = self.verify(argv=argv)
        self.assertIsInstance(proof, LocalProof)
        with self.assertRaises(FrozenInstanceError):
            proof.head = self.base
        encoded = json.dumps(asdict(proof))
        expected = dict(self.request, tree=git(self.source, "rev-parse", "HEAD^{tree}"),
                        command_digest=_hash(argv), paths_digest=_hash(("src",)), venue="local")
        payload = json.loads(encoded)
        self.assertEqual({key: payload[key] for key in expected}, expected)
        self.assertNotIn("PRIVATE", encoded)
        self.assertNotIn(str(self.marker), encoded)
        self.assertEqual(git(self.source, "show-ref"), refs)
        self.assertEqual((self.source / "src/file").read_text(), "unfinished")
        self.assertTrue((self.source / "local-only").exists())
        self.assert_cleaned_up()

    def start_merge(self):
        git(self.source, "checkout", "-q", "main")
        target = commit(self.source, "sibling", "other project")
        git(self.source, "checkout", "-qb", "combined")
        git(self.source, "merge", "--no-ff", "--no-commit", self.head)
        return target

    def test_combined_candidate_uses_new_base_and_both_parents(self):
        target = self.start_merge()
        git(self.source, "commit", "-qm", "combine")
        combined = git(self.source, "rev-parse", "HEAD")
        argv = self.command("""
assert Path("sibling").read_text() == "other project"
assert Path("src/file").read_text() == "change"
""")
        proof = self.verify(base=target, task_branch="combined", head=combined, argv=argv)
        self.assertEqual((proof.base, proof.head), (target, combined))
        self.assertEqual(git(self.source, "rev-parse", "task/alpha/A"), self.head)
        self.assert_cleaned_up()

    def test_extra_in_scope_edit_in_combined_tree_prevents_launch(self):
        target = self.start_merge()
        altered = commit(self.source, "src/file", "extra merge edit")
        with self.assertRaisesRegex(WorkspaceError, "merge"):
            self.verify(base=target, task_branch="combined", head=altered)
        self.assertFalse(self.marker.exists())

    def test_reverted_out_of_scope_change_prevents_launch(self):
        commit(self.source, "other")
        head = commit(self.source, "other", "protected")
        self.assertEqual(git(self.source, "diff", "--name-only", self.base, head), "src/file")
        with self.assertRaisesRegex(WorkspaceError, "outside"):
            self.verify(head=head)
        self.assertFalse(self.marker.exists())

    def test_fresh_but_divergent_refs_prevent_launch(self):
        git(self.source, "checkout", "-q", "main")
        target = commit(self.source, "src/sibling")
        with self.assertRaises(WorkspaceError):
            self.verify(base=target)
        self.assertFalse(self.marker.exists())

    def test_invalid_identity_and_stale_tips_prevent_launch(self):
        for change in (dict(task="A"), dict(repository="sample"), dict(attempt=""),
                       dict(head=self.head[:8]), dict(base="main"), dict(paths=("../src",)),
                       dict(paths=()), dict(argv=()), dict(timeout=0)):
            with self.subTest(change=change), self.assertRaises(WorkspaceError):
                self.verify(**change)
        newer = commit(self.source, "src/next")
        for change in ({}, dict(head=newer, base=self.head)):
            with self.subTest(change=change), self.assertRaises(DestinationMoved):
                self.verify(**change)
        self.assertFalse(self.marker.exists())

    def test_moving_either_ref_during_successful_command_invalidates_proof(self):
        for branch, old, new in (("main", self.base, self.head), ("task/alpha/A", self.head, self.base)):
            ref = "refs/heads/" + branch
            argv = self.command(f"""
subprocess.check_call(["git", "update-ref", {ref!r}, {new!r}, {old!r}], cwd={str(self.source)!r})
""")
            with self.subTest(branch=branch), self.assertRaises(DestinationMoved):
                self.verify(argv=argv)
            self.assertEqual(git(self.source, "rev-parse", ref), new)
            self.assert_cleaned_up()
            git(self.source, "update-ref", ref, old, new)

    def test_failed_or_mutating_commands_leave_no_checkout(self):
        for code, timeout, reason in (
                ("raise SystemExit(7)", 10, "exit 7"),
                ("import time; time.sleep(5)", 1, "timed out"),
                ("Path('src/file').write_text('changed')", 10, "uncommitted"),
                ("subprocess.check_call(['git', 'checkout', 'HEAD^'])", 10, "moved"),
                ("subprocess.check_call(['git', 'checkout', '-b', 'switched'])", 10, "moved")):
            with self.subTest(code=code), self.assertRaisesRegex(WorkspaceError, reason):
                self.verify(argv=self.command(code), timeout=timeout)
            self.assert_cleaned_up()
            self.assertEqual(git(self.source, "rev-parse", "HEAD"), self.head)
