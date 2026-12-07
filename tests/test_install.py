import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

INSTALL = Path(__file__).resolve().parents[1] / "install.sh"


class InstallTest(unittest.TestCase):
    def test_hook_install_in_both_scopes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for scope in ("user", "project"):
                with self.subTest(scope=scope):
                    target = root / f"{scope}'s directory"
                    if scope == "project":
                        target.mkdir()
                    env = {**os.environ, "COPILOT_HOME": str(target)}
                    args = ["--user"] if scope == "user" else ["--project", str(target)]
                    hook_dir = target / ("hooks" if scope == "user" else ".github/hooks")

                    subprocess.run([str(INSTALL), *args, "--dry-run"], env=env, check=True, capture_output=True)
                    self.assertFalse(hook_dir.exists())
                    subprocess.run([str(INSTALL), *args], env=env, check=True, capture_output=True)

                    config_path = hook_dir / "shawnliu1979-reviewer-watchdog.json"
                    script_path = hook_dir / "shawnliu1979-reviewer-watchdog.py"
                    config = json.loads(config_path.read_text())
                    command = config["hooks"]["preToolUse"][0]["command"]
                    script_arg = (
                        ".github/hooks/shawnliu1979-reviewer-watchdog.py"
                        if scope == "project" else str(script_path.resolve())
                    )
                    self.assertEqual(shlex.split(command), ["python3", script_arg])
                    event = {
                        "agentType": "shawnliu1979-reviewer", "agentId": "reviewer-1",
                        "toolName": "view", "cwd": str(root), "toolArgs": {"path": "file.txt"},
                    }
                    for expected in (None, "deny", None, "deny"):
                        result = subprocess.run(
                            command, shell=True, cwd=target if scope == "project" else root,
                            env=env, input=json.dumps(event),
                            text=True, capture_output=True, check=True,
                        )
                        self.assertEqual(json.loads(result.stdout).get("permissionDecision"), expected)

                    if scope == "project":
                        relocated = root / "relocated project"
                        shutil.copytree(target, relocated)
                        event.update(agentId="relocated-reviewer", cwd=str(relocated))
                        result = subprocess.run(
                            command, shell=True, cwd=relocated, env=env, input=json.dumps(event),
                            text=True, capture_output=True, check=True,
                        )
                        self.assertEqual(json.loads(result.stdout), {})

                    config_path.write_text("existing config")
                    script_path.write_text("existing script")
                    subprocess.run([str(INSTALL), *args], env=env, check=True, capture_output=True)
                    self.assertEqual(config_path.read_text(), "existing config")
                    self.assertEqual(script_path.read_text(), "existing script")
                    subprocess.run([str(INSTALL), *args, "--force"], env=env, check=True, capture_output=True)
                    self.assertEqual(
                        shlex.split(json.loads(config_path.read_text())["hooks"]["preToolUse"][0]["command"]),
                        ["python3", script_arg],
                    )
                    self.assertNotEqual(script_path.read_text(), "existing script")


if __name__ == "__main__":
    unittest.main()
