"""A stalled connection to GitHub must not hold the queue: keepalives and a fetch timeout."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

OPS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(OPS))
import lib  # noqa: E402


class GitNetwork(unittest.TestCase):
    def test_ssh_keepalive_is_set_for_every_git_call(self):
        cmd = lib.os.environ["GIT_SSH_COMMAND"]
        for opt in ("ConnectTimeout=", "ServerAliveInterval=", "ServerAliveCountMax="):
            self.assertIn(opt, cmd)

    def test_fetch_has_a_timeout(self):
        with mock.patch.object(lib.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "", "")
            lib.fetch("/tmp")
        self.assertEqual(run.call_args.kwargs["timeout"], lib.FETCH_TIMEOUT)
        self.assertEqual(run.call_args.args[0], ["git", "fetch", "-q", "origin"])
        self.assertLessEqual(lib.FETCH_TIMEOUT, 600)

    def test_a_hung_fetch_raises_instead_of_waiting_forever(self):
        with mock.patch.object(lib.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 1)):
            with self.assertRaises(subprocess.TimeoutExpired):
                lib.fetch("/tmp")

    def test_no_bare_fetch_of_origin_is_left(self):
        for name in ("run", "container.py", "lib.py"):
            text = (OPS / name).read_text()
            lines = [l for l in text.splitlines() if '"fetch", "-q", "origin"' in l and "def fetch" not in l]
            allowed = [l for l in lines if "FETCH_TIMEOUT" in l]
            self.assertEqual(lines, allowed, f"{name}: use lib.fetch() for origin fetches")


if __name__ == "__main__":
    unittest.main()
