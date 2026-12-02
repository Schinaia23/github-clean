import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from builder import detect, orchestrator, prereqs, toolchains, windows_toolchain


class WindowsToolchainTests(unittest.TestCase):
    def make_instance(self, root, major=17, complete=True):
        for name in ("Microsoft Visual Studio/Installer/vswhere.exe", "VS/MSBuild/Current/Bin/MSBuild.exe",
                     "VS/VC/Auxiliary/Build/vcvarsall.bat", "VS/VC/Tools/MSVC/14.44/bin/Hostx64/x64/cl.exe",
                     "VS/VC/Tools/MSVC/14.44/bin/Hostx64/x64/link.exe",
                     "VS/Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        return {"isComplete": complete, "installationPath": str(root / "VS"), "installationVersion": f"{major}.14.1"}

    def test_complete_vs2022_is_selected_with_version_range(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            instance = self.make_instance(root)
            with patch.dict(os.environ, {"ProgramFiles(x86)": directory}), \
                    patch.object(windows_toolchain.subprocess, "check_output", return_value=json.dumps([instance])) as query:
                info = windows_toolchain.find_vs2022()
            self.assertEqual(info["root"], str(root / "VS"))
            self.assertIn("[17.0,18.0)", query.call_args.args[0])

    def test_vs2026_and_incomplete_installations_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for major, complete in ((18, True), (17, False)):
                instance = self.make_instance(root, major, complete)
                with self.subTest(major=major, complete=complete), \
                        patch.dict(os.environ, {"ProgramFiles(x86)": directory}), \
                        patch.object(windows_toolchain.subprocess, "check_output", return_value=json.dumps([instance])):
                    self.assertIsNone(windows_toolchain.find_vs2022())

    def test_missing_linker_is_not_a_complete_toolchain(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            instance = self.make_instance(root)
            (root / "VS/VC/Tools/MSVC/14.44/bin/Hostx64/x64/link.exe").unlink()
            with patch.dict(os.environ, {"ProgramFiles(x86)": directory}), \
                    patch.object(windows_toolchain.subprocess, "check_output", return_value=json.dumps([instance])):
                self.assertIsNone(windows_toolchain.find_vs2022())

    def test_installer_does_not_skip_when_only_vs2026_is_installed(self):
        with patch.object(toolchains, "WIN", True), patch.object(windows_toolchain, "find_vs2022", return_value=None):
            self.assertIsNone(toolchains._detect_vs_msvc())
        self.assertEqual(toolchains.SATISFIES["vs_buildtools"], "windows_vs2022")

    def test_vcvars_keeps_only_compiler_environment(self):
        result = subprocess.CompletedProcess([], 0, "Path=VS2022-bin\nINCLUDE=headers\nLIB=libraries\nVisualStudioVersion=17.0\nVCPKG_BINARY_SOURCES=private\nUNRELATED_SECRET=private\n")
        with patch.object(windows_toolchain.subprocess, "run", return_value=result):
            selected = windows_toolchain.load_environment({"vcvars": "C:/VS 2022/vcvarsall.bat", "root": "C:/VS 2022"})
        self.assertEqual(selected["PATH"], "VS2022-bin")
        self.assertEqual(selected["VCPKG_VISUAL_STUDIO_PATH"], "C:/VS 2022")
        self.assertNotIn("VCPKG_BINARY_SOURCES", selected)
        self.assertNotIn("UNRELATED_SECRET", selected)

    def test_flutter_selection_patch_is_scoped_backed_up_and_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "version").write_text("3.24.5")
            source = root / "packages/flutter_tools/lib/src/windows/visual_studio.dart"
            source.parent.mkdir(parents=True)
            original = "_minimumSupportedVersion.toString(),\nadditionalArguments: <String>[_vswherePrereleaseArgument, '-all']);\n"
            source.write_text(original)
            stamp = root / "bin/cache/flutter_tools.stamp"
            stamp.parent.mkdir(parents=True)
            stamp.touch()
            windows_toolchain.pin_flutter_vs2022(root, Mock())
            updated = source.read_text()
            self.assertEqual(updated.count("[17.0,18.0)"), 2)
            self.assertEqual(source.with_name(source.name + ".dvforge-original").read_text(), original)
            self.assertFalse(stamp.exists())
            windows_toolchain.pin_flutter_vs2022(root, Mock())
            self.assertEqual(source.read_text(), updated)

    def test_unknown_flutter_source_is_not_modified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "version").write_text("3.24.5")
            source = root / "packages/flutter_tools/lib/src/windows/visual_studio.dart"
            source.parent.mkdir(parents=True)
            source.write_text("unknown source")
            with self.assertRaisesRegex(RuntimeError, "Unrecognized"):
                windows_toolchain.pin_flutter_vs2022(root, Mock())
            self.assertEqual(source.read_text(), "unknown source")

    def test_msbuild_and_compiler_path_use_the_selected_installation(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(detect, "host_info", return_value={"os": "Windows", "arch": "x86_64"}):
            build = orchestrator.Build("1.4.9", ["windows-x86_64-msi"], {}, directory, Mock())
            build._windows_env = {"PATH": "VS2022-bin"}
            with patch.object(windows_toolchain, "find_vs2022", return_value={"msbuild": "VS2022/MSBuild.exe"}):
                self.assertEqual(build._find_msbuild(), "VS2022/MSBuild.exe")
            self.assertTrue(build._effective_path().endswith("VS2022-bin"))

    def test_only_windows_targets_require_vs2022(self):
        for target in detect.TARGETS:
            self.assertEqual("windows_vs2022" in detect.required_tools(target, target["host_os"][0]),
                             target["platform"] == "windows")

    def test_vcpkg_keeps_pinned_ports_and_selects_vs2022(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(detect, "host_info", return_value={"os": "Windows", "arch": "x86_64"}):
            root = Path(directory)
            vcpkg = root / "vcpkg"
            vcpkg.mkdir()
            (vcpkg / "vcpkg.exe").touch()
            build = orchestrator.Build("1.4.9", ["windows-x86_64-msi"], {}, directory, Mock())
            build._git_capture = Mock(return_value=(0, build._vcpkg_commit()))
            build._vcpkg_isolate_triplet = Mock(return_value=("isolated", "packages"))
            build._vcpkg_publish_triplet = Mock()
            build.run = Mock()
            with patch.dict(os.environ, {"VCPKG_ROOT": str(vcpkg)}), \
                    patch.object(windows_toolchain, "find_vs2022", return_value={"root": "VS2022"}):
                build.setup_vcpkg("x64-windows-static")
            build.run.assert_called_once()
            self.assertEqual(build.run.call_args.kwargs["env"], {
                "VCPKG_DEFAULT_HOST_TRIPLET": "x64-windows-static", "VCPKG_VISUAL_STUDIO_PATH": "VS2022"})
            self.assertEqual(build._vcpkg_commit(), "120deac3062162151622ca4860575a33844ba10b")
