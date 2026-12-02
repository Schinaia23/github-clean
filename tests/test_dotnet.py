import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from builder import prereqs, toolchains


class DotnetTests(unittest.TestCase):
    def test_portable_sdk_beats_system_runtime_and_is_used_by_builds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sdk = root / ".toolchains/dotnet/dotnet.exe"
            runtime = root / "system/dotnet.exe"
            for executable in (sdk, runtime):
                executable.parent.mkdir(parents=True)
                executable.touch()
            with patch.object(prereqs, "__file__", str(root / "builder/prereqs.py")), \
                    patch.object(prereqs, "_system", return_value="Windows"), \
                    patch.object(prereqs, "_which", return_value=str(runtime)), \
                    patch.dict(os.environ, {"PATH": str(runtime.parent)}), \
                    patch.object(prereqs.subprocess, "check_output", side_effect=lambda cmd, **kw:
                                 "8.0.427 [SDK path]" if cmd[0] == str(sdk) else ""):
                result = prereqs.check_dotnet()
                self.assertTrue(result["present"])
                self.assertEqual(result["path"], str(sdk))
                self.assertEqual(os.environ["DOTNET_ROOT"], str(sdk.parent))
                self.assertEqual(os.environ["PATH"].split(os.pathsep)[0], str(sdk.parent))

    def test_runtime_or_old_sdk_is_insufficient(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = root / "dotnet.exe"
            runtime.touch()
            with patch.object(prereqs, "__file__", str(root / "builder/prereqs.py")), \
                    patch.object(prereqs, "_system", return_value="Windows"), \
                    patch.object(prereqs, "_which", return_value=str(runtime)):
                for output in ("", "7.0.100 [SDK path]", "unrecognized output"):
                    with self.subTest(output=output), patch.object(prereqs.subprocess, "check_output", return_value=output):
                        self.assertFalse(prereqs.check_dotnet()["present"])

    def installer_fixture(self, before, after):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / ".toolchains/dotnet"
            home.mkdir(parents=True)
            executable = home / "dotnet.exe"
            executable.touch()
            statuses = [{"present": present, "path": str(executable)} for present in (before, after)]
            with patch.object(toolchains, "_system", return_value="Windows"), \
                    patch.object(toolchains, "_arch", return_value="x86_64"), \
                    patch.object(toolchains, "WIN", True), \
                    patch.object(toolchains.shutil, "which", return_value=str(executable)), \
                    patch.object(prereqs, "check_dotnet", side_effect=statuses), \
                    patch.object(toolchains.subprocess, "call", return_value=0) as install, \
                    patch.dict(os.environ):
                result = toolchains.install_one("dotnet", directory, Mock())
            return result, install

    def test_runtime_only_does_not_skip_sdk_installation(self):
        result, install = self.installer_fixture(False, True)
        install.assert_called_once_with(["winget", *toolchains.TOOLS["dotnet"]["packages"]["Windows"][1]])
        self.assertIn("DOTNET_ROOT", result["env"]["vars"])
        self.assertEqual(result["env"]["path"], [result["env"]["vars"]["DOTNET_ROOT"]])

    def test_usable_sdk_skips_reinstallation(self):
        _, install = self.installer_fixture(True, True)
        install.assert_not_called()

    def test_zero_installer_exit_with_only_runtime_still_fails(self):
        with self.assertRaisesRegex(RuntimeError, "runtime-only"):
            self.installer_fixture(False, False)
