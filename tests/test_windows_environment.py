import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from builder import environment, prereqs


class WindowsEnvironmentTests(unittest.TestCase):
    def test_winget_ninja_found_without_path_and_available_to_builds(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory, "Microsoft", "WinGet", "Packages",
                              "Ninja-build.Ninja_test", "ninja.exe")
            executable.parent.mkdir(parents=True)
            executable.touch()
            with patch.dict(os.environ, {"LOCALAPPDATA": directory, "PATH": ""}), \
                    patch.object(prereqs, "_system", return_value="Windows"), \
                    patch.object(prereqs, "_which", return_value=None), \
                    patch.object(prereqs, "_run_version", return_value="1.13.2"):
                result = prereqs.check_ninja()
                self.assertTrue(result["present"])
                self.assertEqual(result["path"], str(executable))
                self.assertEqual(os.environ["PATH"].split(os.pathsep)[0], str(executable.parent))

    def test_unrunnable_winget_copy_falls_back_to_visual_studio(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            winget = root / "Microsoft/WinGet/Packages/Ninja-build.Ninja_test/ninja.exe"
            vswhere = root / "Microsoft Visual Studio/Installer/vswhere.exe"
            ninja = root / "Visual Studio/Ninja/ninja.exe"
            for executable in (winget, vswhere, ninja):
                executable.parent.mkdir(parents=True, exist_ok=True)
                executable.touch()
            with patch.dict(os.environ, {"LOCALAPPDATA": directory, "ProgramFiles(x86)": directory, "PATH": ""}), \
                    patch.object(prereqs, "_system", return_value="Windows"), \
                    patch.object(prereqs, "_which", return_value=None), \
                    patch.object(prereqs, "_run_version", side_effect=lambda cmd: "1.13.2" if cmd[0] == str(ninja) else None), \
                    patch.object(prereqs.subprocess, "check_output", return_value=str(ninja) + "\n"):
                self.assertEqual(prereqs.check_ninja()["path"], str(ninja))
                self.assertEqual(os.environ["PATH"].split(os.pathsep)[0], str(ninja.parent))

    def test_unrunnable_ninja_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            ninja = Path(directory, "ninja.exe")
            ninja.touch()
            with patch.object(prereqs, "_ninja_candidates", return_value=iter([str(ninja)])), \
                    patch.object(prereqs, "_run_version", return_value=None):
                self.assertFalse(prereqs.check_ninja()["present"])

    def test_winget_redirected_output_decoded_as_utf8(self):
        with patch.object(environment.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            environment.run_native_installer(["winget", "install", "--id", "Ninja-build.Ninja"], Mock())
        self.assertEqual(run.call_args.kwargs["encoding"], "utf-8")
        self.assertEqual(run.call_args.kwargs["errors"], "replace")

    def install_fixture(self, exit_code, present):
        host = {"os": "Windows", "arch": "x86_64"}
        before = {"ok": False, "host": host, "requirements": [{"id": "ninja"}], "problems": ["ninja"]}
        after = {**before, "ok": True, "problems": []}
        with patch.object(environment, "report", side_effect=[before, after]), \
                patch.object(environment, "required", return_value=(["ninja"], [])), \
                patch.object(environment, "check", side_effect=[{"present": False}, {"present": present}]), \
                patch.object(environment, "run_native_installer", return_value=subprocess.CompletedProcess([], exit_code, "No updates", "")):
            return environment.ensure(["windows-x86_64-exe"], ".", Mock(), auto_install=True)

    def test_no_winget_upgrade_is_accepted_only_with_working_tool(self):
        for code in (0x8A15002B, -1978335189):
            with self.subTest(exit_code=code):
                self.assertTrue(self.install_fixture(code, True)["ok"])
                failed = self.install_fixture(code, False)
                self.assertFalse(failed["ok"])
                self.assertIn("Post-install verification failed", failed["problems"][0])

    def test_other_winget_errors_still_fail(self):
        failed = self.install_fixture(1, True)
        self.assertFalse(failed["ok"])
        self.assertIn("Installer exit 1", failed["problems"][0])
