import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from builder import config_gen, incremental


class LanguageTests(unittest.TestCase):
    def payload(self, **values):
        return json.loads(config_gen.build_custom_env(values)["CUSTOM_TXT"])

    def test_legacy_profiles_preserve_manual_language(self):
        cfg = self.payload(overrideManual="lang=fr")
        self.assertEqual(cfg["override-settings"]["lang"], "fr")

    def test_explicit_language_wins_over_manual_settings(self):
        cfg = self.payload(clientLanguage="it", clientLanguageMode="default",
                           overrideManual="lang=fr", defaultManual="lang=en")
        self.assertEqual(cfg["default-settings"]["lang"], "it")
        self.assertNotIn("lang", cfg["override-settings"])

    def test_locked_and_system_language(self):
        for language in ("it", ""):
            cfg = self.payload(clientLanguage=language, clientLanguageMode="override")
            self.assertEqual(cfg["override-settings"]["lang"], language)
            self.assertNotIn("lang", cfg["default-settings"])

    def test_invalid_language_rejected(self):
        with self.assertRaises(ValueError):
            self.payload(clientLanguage="bogus")


class IncrementalTests(unittest.TestCase):
    def test_identical_reset_input_reuses_timestamp_but_changed_input_does_not(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", directory], check=True)
            source = root / "input.rs"
            source.write_bytes(b"first")
            subprocess.run(["git", "-C", directory, "add", "input.rs"], check=True)
            old = 1600000000000000000
            os.utime(source, ns=(old, old))
            snapshot = incremental.capture(directory)
            self.assertEqual(len(snapshot), 1)
            source.write_bytes(b"first")
            self.assertEqual(incremental.restore(snapshot), 1)
            self.assertEqual(source.stat().st_mtime_ns, old)
            source.write_bytes(b"other")  # Same size, different content.
            changed = source.stat().st_mtime_ns
            self.assertEqual(incremental.restore(snapshot), 0)
            self.assertEqual(source.stat().st_mtime_ns, changed)
            source.unlink()
            self.assertEqual(incremental.restore(snapshot), 0)

    def test_missing_checkout_is_optional(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(incremental.capture(str(Path(directory) / "absent")), {})
