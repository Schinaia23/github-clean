"""Select VS 2022 for the pinned Flutter 3.24.5 and vcpkg toolchains."""

import json
import os
from pathlib import Path
import shutil
import subprocess

VS_VERSION_RANGE = "[17.0,18.0)"


def find_vs2022():
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft Visual Studio/Installer/vswhere.exe"
    if not vswhere.is_file():
        return None
    try:
        output = subprocess.check_output([
            str(vswhere), "-latest", "-products", "*", "-version", VS_VERSION_RANGE,
            "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
            "Microsoft.VisualStudio.Component.VC.CMake.Project", "-format", "json", "-utf8"],
            encoding="utf-8", errors="replace", timeout=20)
        instances = json.loads(output)
        if not isinstance(instances, list):
            return None
        for instance in instances:
            if not isinstance(instance, dict) or not instance.get("isComplete") or not instance.get("installationVersion", "").startswith("17."):
                continue
            root = Path(instance["installationPath"])
            msbuild = root / "MSBuild/Current/Bin/MSBuild.exe"
            vcvars = root / "VC/Auxiliary/Build/vcvarsall.bat"
            cmake = root / "Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"
            for compiler in sorted((root / "VC/Tools/MSVC").glob("*/bin/Hostx64/x64/cl.exe"), reverse=True):
                if all(p.is_file() for p in (compiler, compiler.with_name("link.exe"), msbuild, vcvars, cmake)):
                    return {"root": str(root), "msbuild": str(msbuild), "vcvars": str(vcvars),
                            "compiler": str(compiler), "version": instance["installationVersion"]}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        pass
    return None


def load_environment(info):
    """Read vcvarsall's compiler environment without changing system settings."""
    comspec = os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe")
    command = f'"{comspec}" /d /u /s /c ""{info["vcvars"]}" x64 >nul && set"'
    result = subprocess.run(command, capture_output=True, encoding="utf-16-le",
                            errors="replace", timeout=60)
    if result.returncode:
        raise RuntimeError(f"VS 2022 vcvarsall failed (exit {result.returncode}); check the C++ workload and Windows SDK.")
    selected = {}
    # Do not retain or log unrelated environment values returned by `set`.
    for line in result.stdout.splitlines():
        key, separator, value = line.partition("=")
        upper = key.upper()
        if separator and (upper in {"PATH", "INCLUDE", "LIB", "LIBPATH", "DEVENVDIR", "VISUALSTUDIOVERSION"}
                          or upper.startswith(("VCTOOLS", "VCINSTALLDIR", "VSCMD", "VSINSTALLDIR", "WINDOWSSDK", "UNIVERSALCRT", "UCRT"))):
            selected["PATH" if upper == "PATH" else key] = value
    if not selected.get("PATH") or not selected.get("INCLUDE") or not selected.get("LIB"):
        raise RuntimeError("VS 2022 vcvarsall did not provide PATH, INCLUDE and LIB; repair the C++ workload.")
    selected["VCPKG_VISUAL_STUDIO_PATH"] = info["root"]
    return selected


def pin_flutter_vs2022(home, log):
    """Keep the local pinned Flutter SDK from selecting an installed VS 2026."""
    source = Path(home) / "packages/flutter_tools/lib/src/windows/visual_studio.dart"
    version = Path(home) / "version"
    if not version.is_file() or version.read_text(encoding="utf-8").strip() != "3.24.5":
        raise RuntimeError("VS selection patch requires the project-local Flutter 3.24.5 SDK.")
    text = source.read_text(encoding="utf-8")
    marker = "// DVFORGE_VS2022"
    if marker in text:
        return
    old_min = "_minimumSupportedVersion.toString(),"
    old_fallback = "additionalArguments: <String>[_vswherePrereleaseArgument, '-all']);"
    if text.count(old_min) != 1 or text.count(old_fallback) != 1:
        raise RuntimeError("Unrecognized Flutter Visual Studio detection source; cannot safely select VS 2022.")
    backup = source.with_name(source.name + ".dvforge-original")
    if not backup.exists():
        shutil.copy2(source, backup)
    text = text.replace(old_min, f"'{VS_VERSION_RANGE}', {marker}")
    text = text.replace(old_fallback, "additionalArguments: <String>[_vswherePrereleaseArgument, '-all', "
                        f"_vswhereMinVersionArgument, '{VS_VERSION_RANGE}']);")
    source.write_text(text, encoding="utf-8")
    # Flutter's launcher must rebuild its snapshot after changing tool sources.
    stamp = Path(home) / "bin/cache/flutter_tools.stamp"
    if stamp.exists():
        stamp.unlink()
    log("  Flutter 3.24.5: selecting Visual Studio 2022; original detection source backed up.")
