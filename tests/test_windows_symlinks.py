from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from builder import detect, environment, prereqs


class WindowsSymlinkTests(unittest.TestCase):
    def test_link_privilege_failure_has_actionable_hint_and_cleans_probe(self):
        with tempfile.TemporaryDirectory() as directory:
            error = OSError("Privilege not held")
            error.winerror = 1314
            with patch.object(prereqs, "__file__", str(Path(directory) / "builder/prereqs.py")), \
                    patch.object(prereqs, "_system", return_value="Windows"), \
                    patch.object(prereqs.os, "symlink", side_effect=error):
                result = prereqs.check_windows_symlinks()
            self.assertFalse(result["present"])
            self.assertIn("ms-settings:developers", result["hint"])
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_successful_probe_is_installed(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(prereqs, "__file__", str(Path(directory) / "builder/prereqs.py")), \
                    patch.object(prereqs, "_system", return_value="Windows"), \
                    patch.object(prereqs.os, "symlink") as create:
                self.assertTrue(prereqs.check_windows_symlinks()["present"])
            self.assertTrue(create.call_args.kwargs["target_is_directory"])
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_only_windows_targets_require_symlink_probe(self):
        for target in detect.TARGETS:
            with self.subTest(target=target["id"]):
                tools = detect.required_tools(target, target["host_os"][0])
                self.assertEqual("windows_symlinks" in tools, target["platform"] == "windows")

    def test_preflight_reports_fix_before_compilation(self):
        with patch.object(environment, "required", return_value=(["windows_symlinks"], [])), \
                patch.object(environment, "check", return_value={"present": False, "hint": "Enable Developer Mode"}):
            result = environment.report(["windows-x86_64-msi"], {"os": "Windows", "arch": "x86_64"})
        self.assertFalse(result["ok"])
        self.assertIn("Enable Developer Mode", result["problems"][0])
