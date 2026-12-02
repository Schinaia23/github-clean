import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from builder import detect, orchestrator


class RebuildRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        with patch.object(detect, "host_info", return_value={"os": "Windows", "arch": "x86_64"}):
            self.build = orchestrator.Build("1.4.9", ["windows-x86_64-exe"], {}, str(self.root), Mock())
        self.src = Path(self.build.src_dir)
        (self.src / "src").mkdir(parents=True)
        (self.src / "Cargo.toml").write_text('[package]\nname = "test"\nversion = "1.4.9"\n')
        self.script = self.src / "build.rs"
        self.script.write_text('fn main() {}')
        os.utime(self.script, ns=(1600000000000000000, 1600000000000000000))

    def test_missing_output_invalidates_generator_without_removing_cache(self):
        cache = self.src / "target" / "dependency"
        cache.parent.mkdir()
        cache.write_bytes(b"keep")
        before = self.script.stat().st_mtime_ns
        self.build._ensure_version_generation()
        self.assertGreater(self.script.stat().st_mtime_ns, before)
        self.assertFalse((self.src / "src/version.rs").exists())
        self.assertEqual(cache.read_bytes(), b"keep")

    def test_valid_output_reuses_generator_but_changed_package_version_does_not(self):
        version = self.src / "src/version.rs"
        version.write_text('pub const VERSION: &str = "1.4.9";\npub const BUILD_DATE: &str = "2026-11-03 10:00";\n')
        before = self.script.stat().st_mtime_ns
        self.build._ensure_version_generation()
        self.assertEqual(self.script.stat().st_mtime_ns, before)
        (self.src / "Cargo.toml").write_text('[package]\nversion = "1.5.0"\n')
        self.build._ensure_version_generation()
        self.assertGreater(self.script.stat().st_mtime_ns, before)

    def test_git_clean_preserves_generated_version(self):
        subprocess.run(["git", "init", "-q", str(self.src)], check=True)
        version = self.src / "src/version.rs"
        version.write_text("generated")
        junk = self.src / "unwanted"
        junk.touch()
        command = ["git", "clean", "-fdx"]
        for rel in orchestrator.SOURCE_CACHE_KEEP:
            command += ["-e", "/" + rel]
        subprocess.run(command, cwd=self.src, capture_output=True, check=True)
        self.assertEqual(version.read_text(), "generated")
        self.assertFalse(junk.exists())

    def test_flutter_patch_first_apply_repeat_and_incompatibility(self):
        sdk = self.root / "flutter"
        (sdk / "bin").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(sdk)], check=True)
        source = sdk / "file.dart"
        source.write_text("old\n")
        patches = self.root / "patches"
        patches.mkdir()
        self.build.patches_dir = str(patches)
        (patches / "flutter_3.24.4_dropdown_menu_enableFilter.diff").write_text(
            "diff --git a/file.dart b/file.dart\n--- a/file.dart\n+++ b/file.dart\n@@ -1 +1 @@\n-old\n+new\n")
        original_which = orchestrator.shutil.which
        def which(executable, **kwargs):
            return str(sdk / "bin/flutter.bat") if executable == "flutter" else original_which(executable, **kwargs)
        with patch.object(orchestrator.shutil, "which", side_effect=which):
            self.build._patch_flutter_dropdown()
            self.assertEqual(source.read_text(), "new\n")
            first_stamp = source.stat().st_mtime_ns
            self.build._patch_flutter_dropdown()
            self.assertEqual(source.stat().st_mtime_ns, first_stamp)
            source.write_text("incompatible\n")
            with self.assertRaisesRegex(RuntimeError, "incompatible"):
                self.build._patch_flutter_dropdown()
            self.assertEqual(source.read_text(), "incompatible\n")
