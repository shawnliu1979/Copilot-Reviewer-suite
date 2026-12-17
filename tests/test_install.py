import json
import os
import shutil
import subprocess
import sys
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
                    hook = config["hooks"]["preToolUse"][0]
                    command = hook["bash"]
                    self.assertIn("powershell", hook)
                    if scope == "project":
                        self.assertIn(".github/hooks/shawnliu1979-reviewer-watchdog.py", command)
                        self.assertNotIn(str(target), command)
                    else:
                        self.assertIn("COPILOT_HOME", command)
                    event = {
                        "agentType": "shawnliu1979-reviewer", "agentId": "reviewer-1",
                        "toolName": "view", "cwd": str(root), "toolArgs": {"path": "file.txt"},
                    }
                    for expected in (None, "deny", None, "deny"):
                        result = subprocess.run(
                            ["bash", "-c", command], cwd=target if scope == "project" else root,
                            env=env, input=json.dumps(event),
                            text=True, capture_output=True, check=True,
                        )
                        self.assertEqual(json.loads(result.stdout).get("permissionDecision"), expected)

                    if scope == "project":
                        relocated = root / "relocated project"
                        shutil.copytree(target, relocated)
                        event.update(agentId="relocated-reviewer", cwd=str(relocated))
                        result = subprocess.run(
                            ["bash", "-c", command], cwd=relocated, env=env, input=json.dumps(event),
                            text=True, capture_output=True, check=True,
                        )
                        self.assertEqual(json.loads(result.stdout), {})

                    config_path.write_text("existing config")
                    script_path.write_text("existing script")
                    subprocess.run([str(INSTALL), *args], env=env, check=True, capture_output=True)
                    self.assertEqual(config_path.read_text(), "existing config")
                    self.assertEqual(script_path.read_text(), "existing script")
                    subprocess.run([str(INSTALL), *args, "--force"], env=env, check=True, capture_output=True)
                    self.assertEqual(json.loads(config_path.read_text()), config)
                    self.assertNotEqual(script_path.read_text(), "existing script")

    def test_missing_python_does_not_block_install_or_hook(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            for name in ("bash", "dirname", "basename", "mkdir", "cp", "find"):
                executable = shutil.which(name)
                self.assertIsNotNone(executable, name)
                (bin_dir / name).symlink_to(executable)
            target = root / "home"
            env = {**os.environ, "PATH": str(bin_dir), "COPILOT_HOME": str(target)}
            result = subprocess.run(
                [str(INSTALL)], env=env, text=True, capture_output=True, check=True,
            )
            self.assertIn("警告", result.stderr)
            config = json.loads((target / "hooks" / "shawnliu1979-reviewer-watchdog.json").read_text())
            command = config["hooks"]["preToolUse"][0]["bash"]
            result = subprocess.run(
                [str(bin_dir / "bash"), "-c", command], env=env, input="{}",
                text=True, capture_output=True, check=True,
            )
            self.assertEqual(json.loads(result.stdout), {})
            self.assertIn("Python 3", result.stderr)

            existing = subprocess.run([str(INSTALL)], env=env, text=True, capture_output=True)
            self.assertNotEqual(existing.returncode, 0)
            self.assertIn("--force", existing.stderr)

            (bin_dir / "python").symlink_to(sys.executable)
            installed = subprocess.run(
                [str(INSTALL), "--force"], env=env, text=True, capture_output=True, check=True,
            )
            self.assertIn(str(bin_dir / "python"), installed.stdout)
            event = {
                "agentType": "shawnliu1979-reviewer", "agentId": "reviewer",
                "toolName": "view", "cwd": str(root), "toolArgs": {"path": "file.txt"},
            }
            results = []
            for _ in range(2):
                result = subprocess.run(
                    [str(bin_dir / "bash"), "-c", command], env=env, input=json.dumps(event),
                    text=True, capture_output=True, check=True,
                )
                results.append(json.loads(result.stdout).get("permissionDecision"))
            self.assertEqual(results, [None, "deny"])

            (target / "hooks" / "shawnliu1979-reviewer-watchdog.sh").unlink()
            result = subprocess.run(
                [str(bin_dir / "bash"), "-c", command], env=env, input="{}",
                text=True, capture_output=True, check=True,
            )
            self.assertEqual(json.loads(result.stdout), {})
            self.assertIn("launcher missing", result.stderr)


if __name__ == "__main__":
    unittest.main()
