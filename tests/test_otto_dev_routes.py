"""Only stub executables are reachable in the command tests."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from otto.dispatch_workers import _GATE
ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    from otto_dev_routes import VERSIONS, author_command, author_environment, commit_reply


NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)


class AuthorRoutes(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"OTTO_MODAL_BASE_URL": "https://modal.example/v1"}))
        self.binary = self.enterContext(patch("otto_dev_routes.shutil.which",
                                              side_effect=lambda name: "/mock/" + name))
        self.version = self.enterContext(patch("otto_dev_routes.subprocess.check_output",
            side_effect=lambda argv, **_: VERSIONS[Path(argv[0]).name] + "\n"))

    def test_only_meta_authors_receive_their_host_binding(self):
        with patch.dict(os.environ, {"META_API_KEY": "fixture-only", "OTHER": "private",
                                     "LANG": "C"}, clear=True):
            self.assertEqual(author_environment("N"),
                             {"LANG": "C", "META_API_KEY": "fixture-only"})
            self.assertEqual(author_environment("S"), {"LANG": "C"})
            for route in ("", "T", "R"):
                with self.assertRaises(ValueError):
                    author_environment(route)
            self.assertNotIn("fixture-only", repr(author_command("N", now=NOW)))

    def test_cold_host_refuses_before_work_and_login_is_left_to_muse(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"HOME": tmp, "META_API_KEY": "  "}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "hold before reservation"):
                author_environment("N")
            login = Path(tmp) / ".config/muse/auth.json"
            login.parent.mkdir(parents=True)
            login.touch()
            with patch.object(Path, "open", side_effect=AssertionError("read login")):
                self.assertEqual(author_environment("N"), {"HOME": tmp})

    def test_modal_and_astra_are_distinct_and_sandboxed(self):
        for route, model in (("X", "zai-org/GLM-5.4"), ("S", "gpt-6.3-astra")):
            cmd = author_command(route, now=NOW)
            self.assertEqual(cmd[0], "/mock/codex")
            self.assertEqual(cmd[cmd.index("--model") + 1], model)
            self.assertIn("--ignore-user-config", cmd)
            self.assertEqual(cmd[cmd.index("--sandbox") + 1], "workspace-write")
            self.assertNotIn("xhigh", repr(cmd))
            self.assertEqual(cmd[-1], "-")
            if route == "X":
                self.assertIn('model_provider="modal"', cmd)
                self.assertIn('model_providers.modal.wire_api="responses"', cmd)
                self.assertIn('model_providers.modal.env_key="MODAL_PROXY_TOKEN"', cmd)
                self.assertIn('model_providers.modal.base_url="https://modal.example/v1"', cmd)
                self.assertIn('shell_environment_policy.exclude=["MODAL_PROXY_TOKEN"]', cmd)
                self.assertNotIn("astra", repr(cmd))
            else:
                self.assertIn('model_reasoning_effort="high"', cmd)
                self.assertNotIn("modal", repr(cmd).lower())

    def test_modal_is_scoped_to_x_and_never_appears_in_argv(self):
        with patch.dict(os.environ, {"OTTO_MODAL_BASE_URL": "https://modal.example/v1/",
                                     "MODAL_PROXY_TOKEN": "fixture-only",
                                     "META_API_KEY": "fixture-ember"}, clear=True):
            self.assertEqual(author_environment("X"), {"MODAL_PROXY_TOKEN": "fixture-only"})
            for route in ("S", "N"):
                self.assertNotIn("MODAL_PROXY_TOKEN", author_environment(route))
            self.assertNotIn("fixture-only", repr(author_command("X", now=NOW)))

    def test_modal_missing_or_invalid_binding_stops_early(self):
        for endpoint in ("", "http://example.org/v1", "https://user@example.org/v1",
                         'https://example.org/v1?query', 'https://example.org/v1"'):
            with patch.dict(os.environ, {"OTTO_MODAL_BASE_URL": endpoint}):
                with self.assertRaisesRegex(RuntimeError, "endpoint"):
                    author_environment("X")
        with patch.dict(os.environ, {"MODAL_PROXY_TOKEN": ""}):
            with self.assertRaisesRegex(RuntimeError, "Modal access"):
                author_environment("X")

    def test_standard_ember_until_exact_boundary(self):
        stop = datetime(2026, 12, 15, 23, 59, tzinfo=timezone(timedelta(hours=-8)))
        cmd = author_command("N", now=stop - timedelta(microseconds=1))
        self.assertEqual(cmd[:8], ("/mock/muse", "exec", "--provider", "meta",
                         "--model", "muse-ember-1.1", "--contributor-mode", "off"))
        self.assertNotIn("--yolo", cmd)
        self.assertEqual(cmd[cmd.index("--workspace") + 1], ".")
        for t in (stop, stop.astimezone(timezone.utc) + timedelta(seconds=1)):
            with self.assertRaisesRegex(ValueError, "cutoff"):
                author_command("N", now=t)
        self.assertEqual(self.version.call_count, 1)

    @unittest.skipUnless(os.name == "posix", "local author hosts use POSIX")
    def test_gated_meta_cli_receives_separate_prompt_and_no_inherited_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fake = root / "muse"
            fake.write_text("#!/bin/sh\n" + """
test "$2" = "--provider" || exit 2
test -z "$META_API_KEY" || exit 3
while test "$1" != "--prompt-file" && test "$#" -gt 0; do shift; done
test "$#" -gt 1 || exit 4
case "$*" in
  *--api-key-stdin*) test "$(cat)" = "fixture-only" || exit 5 ;;
  *) exit 6 ;;
esac
cat "$2"
""")
            fake.chmod(0o700)
            self.binary.side_effect = None
            self.binary.return_value = str(fake)
            packet = root / "prompt"
            packet.write_text("verified instructions")
            # Exercise the transport independently of the real wall clock.
            with patch("otto_dev_routes.META_STOP", datetime(2100, 1, 1, tzinfo=timezone.utc)):
                cmd = author_command("N", now=NOW, prompt_file=packet)
            with patch.dict(os.environ, {"META_API_KEY": "fixture-only"}):
                result = subprocess.run((sys.executable, "-I", "-c", _GATE, *cmd),
                                        env=author_environment("N"), input=b"1",
                                        capture_output=True, timeout=10)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, b"verified instructions", b""))

    def test_no_fallback(self):
        for bad in ("web", "", "R", "x"):
            with self.assertRaises(ValueError):
                author_command(bad, now=NOW)
        with self.assertRaises(ValueError):
            author_command("N", now=NOW.replace(tzinfo=None))
        self.binary.assert_not_called()
        self.version.side_effect = None
        self.version.return_value = "wrong"
        with self.assertRaisesRegex(RuntimeError, "unexpected codex"):
            author_command("X", now=NOW)
        self.binary.side_effect = None
        for bad in (None, "./muse"):
            self.binary.return_value = bad
            with self.assertRaisesRegex(RuntimeError, "missing absolute muse"):
                author_command("N", now=NOW)

    @unittest.skipUnless(os.name == "posix", "local author hosts use POSIX")
    def test_gate_packet_and_isolated_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            work = root / "clone"
            work.mkdir()
            fake = root / "codex"
            fake.write_text("#!/bin/sh\npwd\ncat\n")
            fake.chmod(0o700)
            self.binary.side_effect = None
            self.binary.return_value = str(fake)
            packet = root / "prompt"
            with self.assertRaises(ValueError):
                author_command("X", now=NOW, prompt_file=Path("prompt"))
            packet.write_bytes(b"original")
            cmd = author_command("X", now=NOW, prompt_file=packet)
            self.assertNotIn("original", cmd)
            def run(signal):
                return subprocess.run((sys.executable, "-I", "-c", _GATE, *cmd),
                                      input=signal, cwd=work, capture_output=True, timeout=10)
            self.assertEqual(run(b"0").returncode, 125)
            self.assertEqual(run(b"1").stdout, f"{work}\noriginal".encode())
            packet.write_bytes(b"changed")
            failed = run(b"1")
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn(b"packet changed", failed.stderr)


class AuthorReply(unittest.TestCase):
    def setUp(self):
        from otto.dispatch_workspace import _git
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.git = lambda *args: _git(self.root, *args)
        self.git("init", "--template=")
        (self.root / "base").write_text("base")
        self.git("add", "base")
        self.git("-c", "user.name=Original", "-c", "user.email=base@example.invalid",
                 "commit", "-m", "base")

    def commit(self, *files):
        return commit_reply(self.root, paths=files, task="task:demo/A")

    def test_literal_names_and_clean_repeat_with_disabled_hooks(self):
        hook = self.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\ntouch side-effect\nexit 1\n")
        hook.chmod(0o700)
        (self.root / "[brackets]").write_text("new")
        (self.root / "base").write_text("updated")
        before = self.git("rev-parse", "HEAD")
        with patch.dict(os.environ, {"GIT_DIR": "/invalid"}):
            result = self.commit("base", "[brackets]")
        self.assertNotEqual(before, result)
        self.assertEqual(self.git("rev-parse", "HEAD"), result)
        self.assertFalse((self.root / "side-effect").exists())
        self.assertEqual(self.git("log", "-1", "--format=%an <%ae>"), "Otto <dispatch@example.invalid>")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.commit("base"), result)

    def test_no_partial_stage_on_outside_change(self):
        (self.root / "base").write_text("updated")
        (self.root / "other").write_text("accidental")
        with self.assertRaisesRegex(ValueError, "unexpected author"):
            self.commit("base")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.git("add", "other")
        with self.assertRaisesRegex(ValueError, "unexpected author"):
            self.commit("base")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "other")

    def test_rename_checks_source_and_staged_delete(self):
        self.git("mv", "base", "renamed")
        with self.assertRaisesRegex(ValueError, "unexpected author"):
            self.commit("renamed")
        self.commit("base", "renamed")
        self.assertEqual(self.git("ls-files"), "renamed")
