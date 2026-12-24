import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from util import run_cli

POSIX = os.name != "nt"


def poisoned_env():
    env = dict(os.environ)
    env.update(
        {
            "GIT_DIR": "/nonexistent/real-repo",
            "GIT_WORK_TREE": "/nonexistent/worktree",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "user.name",
            "GIT_CONFIG_VALUE_0": "poison",
            "GIT_CONFIG_GLOBAL": "/tmp/hookenv-global-config",
            "HOOKENV_MARK": "yes",
        }
    )
    return env


CHILD_PROBE = (
    "import json, os\n"
    "names = ['GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_CONFIG_COUNT', 'GIT_CONFIG_KEY_0', "
    "'GIT_CONFIG_VALUE_0', 'GIT_CONFIG_GLOBAL', 'HOOKENV_MARK']\n"
    "print(json.dumps({n: os.environ.get(n) for n in names}))\n"
)


class RunTests(unittest.TestCase):
    def test_poisoned_variables_are_removed_and_others_survive(self):
        proc = run_cli("--", sys.executable, "-c", CHILD_PROBE, env=poisoned_env())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        seen = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertIsNone(seen["GIT_DIR"])
        self.assertIsNone(seen["GIT_WORK_TREE"])
        self.assertIsNone(seen["GIT_CONFIG_COUNT"])
        self.assertIsNone(seen["GIT_CONFIG_KEY_0"])
        self.assertIsNone(seen["GIT_CONFIG_VALUE_0"])
        self.assertEqual(seen["GIT_CONFIG_GLOBAL"], "/tmp/hookenv-global-config")
        self.assertEqual(seen["HOOKENV_MARK"], "yes")

    def test_keep_config_count_keeps_its_pairs(self):
        proc = run_cli("--keep", "GIT_CONFIG_COUNT", "--", sys.executable, "-c", CHILD_PROBE, env=poisoned_env())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        seen = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertIsNone(seen["GIT_DIR"])
        self.assertEqual(seen["GIT_CONFIG_COUNT"], "1")
        self.assertEqual(seen["GIT_CONFIG_KEY_0"], "user.name")
        self.assertEqual(seen["GIT_CONFIG_VALUE_0"], "poison")

    def test_keep_preserves_named_variable(self):
        env = dict(os.environ, GIT_DIR="/keep/me")
        proc = run_cli("--keep=GIT_DIR", "--", sys.executable, "-c", "import os; print(os.environ.get('GIT_DIR'))", env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "/keep/me")

    def test_exit_code_and_stdout_passthrough(self):
        proc = run_cli("--", sys.executable, "-c", "print('hello'); raise SystemExit(7)")
        self.assertEqual(proc.returncode, 7)
        self.assertEqual(proc.stdout, "hello\n")

    def test_stdin_passthrough(self):
        proc = run_cli("--", sys.executable, "-c", "import sys; print('got:' + sys.stdin.read())", input="abc")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, "got:abc\n")

    def test_argv_after_double_dash_is_untouched(self):
        proc = run_cli("--", sys.executable, "-c", "import sys; print(sys.argv[1:])", "--", "x", "--keep")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "['--', 'x', '--keep']")

    def test_command_without_double_dash(self):
        proc = run_cli(sys.executable, "-c", "print('ok')")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "ok")

    def test_missing_command_is_127(self):
        proc = run_cli("--", "definitely-not-a-real-command-xyz")
        self.assertEqual(proc.returncode, 127)

    @unittest.skipUnless(POSIX, "POSIX signal and permission semantics")
    def test_not_executable_is_126(self):
        folder = tempfile.mkdtemp(prefix="hookenv-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        script = Path(folder) / "not-exec.sh"
        script.write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
        script.chmod(stat.S_IRUSR | stat.S_IWUSR)
        proc = run_cli("--", str(script))
        self.assertEqual(proc.returncode, 126)

    @unittest.skipUnless(POSIX, "POSIX signal semantics")
    def test_child_signal_is_reraised(self):
        proc = run_cli("--", sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGTERM)")
        self.assertEqual(proc.returncode, -15)


class ListTests(unittest.TestCase):
    def test_list_prints_names_and_source(self):
        proc = run_cli("--list")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        names = proc.stdout.splitlines()
        self.assertIn("GIT_DIR", names)
        self.assertIn("GIT_WORK_TREE", names)
        self.assertIn("source=", proc.stderr)

    @unittest.skipUnless(shutil.which("git"), "git is needed for the parity check")
    def test_list_matches_git(self):
        git = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True)
        expected = {line.strip() for line in git.stdout.splitlines() if line.strip()}
        proc = run_cli("--list")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listed = {n for n in proc.stdout.splitlines() if not n.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))}
        self.assertEqual(listed, expected)

    def test_fallback_when_git_is_missing(self):
        empty = tempfile.mkdtemp(prefix="hookenv-path-")
        self.addCleanup(shutil.rmtree, empty, ignore_errors=True)
        env = dict(os.environ, PATH=empty)
        proc = run_cli("--list", env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("GIT_DIR", proc.stdout.splitlines())
        self.assertIn("source=fallback", proc.stderr)
        self.assertIn("built-in", proc.stderr)

    def test_fallback_note_on_normal_run(self):
        empty = tempfile.mkdtemp(prefix="hookenv-path-")
        self.addCleanup(shutil.rmtree, empty, ignore_errors=True)
        env = dict(os.environ, PATH=empty)
        proc = run_cli("--", sys.executable, "-c", "import os; print(os.environ.get('GIT_DIR'))", env=dict(env, GIT_DIR="/x"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "None")
        self.assertIn("built-in", proc.stderr)


class UsageTests(unittest.TestCase):
    def test_no_arguments_is_usage_error(self):
        proc = run_cli()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("no command given", proc.stderr)

    def test_keep_without_value_is_usage_error(self):
        proc = run_cli("--keep")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--keep needs a NAME", proc.stderr)

    def test_unknown_option_is_usage_error(self):
        proc = run_cli("--bogus", "--", sys.executable, "-c", "print(1)")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("unknown option", proc.stderr)

    def test_version_and_help(self):
        self.assertEqual(run_cli("--version").stdout.strip(), "hookenv 0.1.0")
        proc = run_cli("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("usage: hookenv", proc.stdout)


if __name__ == "__main__":
    unittest.main()
