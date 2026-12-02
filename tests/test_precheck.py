import io
import unittest
from unittest.mock import patch

from builder import precheck


class PrecheckTests(unittest.TestCase):
    def test_windows_encoding_and_portable_environment(self):
        buffer = io.BytesIO()
        output = io.TextIOWrapper(buffer, encoding="cp1252")
        self.addCleanup(output.close)
        rows = [{"label": "SDK \u2713", "present": True, "path": "", "version": ""}]

        def scan():
            apply_env.assert_called_once_with(precheck.ROOT_DIR)
            return rows

        with patch.object(precheck.toolchains, "apply_persisted_env") as apply_env, \
                patch.object(precheck.prereqs, "summary", side_effect=scan), \
                patch.object(precheck.sys, "stdout", output), \
                patch.object(precheck.sys, "argv", ["precheck.py"]):
            self.assertEqual(precheck.main(), 0)
        output.flush()
        self.assertIn("[OK] SDK \\u2713", buffer.getvalue().decode("cp1252"))

    def test_missing_tools_return_nonzero(self):
        with patch.object(precheck.toolchains, "apply_persisted_env"), \
                patch.object(precheck.prereqs, "summary", return_value=[
                    {"label": "Ninja", "present": False}]), \
                patch.object(precheck.sys, "stdout", io.StringIO()), \
                patch.object(precheck.sys, "argv", ["precheck.py"]):
            self.assertEqual(precheck.main(), 1)
