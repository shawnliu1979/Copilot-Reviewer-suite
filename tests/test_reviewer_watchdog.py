import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "hooks" / "shawnliu1979-reviewer-watchdog.py"


class WatchdogTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.env = {**os.environ, "REVIEWER_WATCHDOG_DIR": self.directory.name}

    def run_hook(self, event):
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps(event), text=True, capture_output=True, env=self.env,
            check=True,
        )
        return json.loads(result.stdout)

    def test_only_same_reviewer_and_range_is_blocked(self):
        event = {
            "agentType": "shawnliu1979-reviewer", "agentId": "reviewer-1",
            "toolName": "view", "cwd": self.directory.name,
            "toolArgs": {"path": "example.txt", "view_range": [1, 10]},
        }
        self.assertEqual(self.run_hook(event), {})
        self.assertEqual(self.run_hook({**event, "agentType": None}), {})
        self.assertEqual(self.run_hook({**event, "agentType": "other"}), {})
        self.assertEqual(self.run_hook({**event, "agentId": "reviewer-2"}), {})
        self.assertEqual(self.run_hook({
            **event, "toolArgs": {"path": "example.txt", "view_range": [11, 20]},
        }), {})
        self.assertEqual(self.run_hook({
            **event, "toolArgs": {
                "path": "example.txt", "view_range": [1, 10], "forceReadLargeFiles": True,
            },
        }), {})
        denied = self.run_hook(event)
        self.assertEqual(denied["permissionDecision"], "deny")
        self.assertIn("Reuse the earlier result", denied["permissionDecisionReason"])
        self.assertIn("batch read budget", denied["permissionDecisionReason"])
        self.assertEqual(self.run_hook(event), {})
        denied_again = self.run_hook(event)
        self.assertEqual(denied_again["permissionDecision"], "deny")
        self.assertIn("one reread has already been used", denied_again["permissionDecisionReason"])
        self.assertIn("REVIEW: INCOMPLETE", denied_again["permissionDecisionReason"])
        self.assertEqual(self.run_hook(event)["permissionDecision"], "deny")

    def test_parallel_duplicate_is_atomic(self):
        event = {
            "agentType": "shawnliu1979-reviewer", "agentId": "reviewer-1",
            "toolName": "view", "cwd": self.directory.name,
            "toolArgs": {"path": "example.txt"},
        }
        for _ in range(2):
            processes = [
                subprocess.Popen(
                    [sys.executable, str(SCRIPT)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, text=True, env=self.env,
                )
                for _ in range(2)
            ]
            for process in processes:
                process.stdin.write(json.dumps(event))
                process.stdin.close()
                process.stdin = None
            results = []
            for process in processes:
                output, error = process.communicate(timeout=10)
                self.assertEqual(process.returncode, 0, error)
                results.append(json.loads(output).get("permissionDecision"))
            self.assertCountEqual(results, [None, "deny"])


if __name__ == "__main__":
    unittest.main()
