"""Reset only preprocess.py-generated sections before repeated MSI packaging."""
from pathlib import Path
import re
from xml.sax.saxutils import escape

GENERATED_SECTIONS = (
    ("Includes.wxi", "PreVars", "PreVars"),
    # The upstream start marker contains this typo.
    ("Components/RustDesk.wxs", "AutoComonent", "AutoComponent"),
    ("Components/Regs.wxs", "Arp", "Arp"),
    ("Fragments/AddRemoveProperties.wxs", "Arp", "Arp"),
    ("Fragments/AddRemoveProperties.wxs", "CustomClientProps", "CustomClientProps"),
    ("Fragments/Upgrades.wxs", "Upgrade", "Upgrade"),
    ("Package.wxs", "CustomBitmaps", "CustomBitmaps"),
)


def reset_generated_sections(msi_dir):
    changed = 0
    for relative, start, end in GENERATED_SECTIONS:
        path = Path(msi_dir) / "Package" / relative
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines) if f"<!--${start}Start$-->" in line]
        ends = [i for i, line in enumerate(lines) if f"<!--${end}End$-->" in line]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            raise RuntimeError(f"Invalid MSI generation markers: {path}")
        del lines[starts[0] + 1:ends[0]]
        updated = "".join(lines)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    return changed


def enhance_installer(msi_dir, culture="en-us"):
    """Apply repeatable packaging improvements without changing client data."""
    if culture not in ("en-us", "it-it"):
        raise ValueError("Unsupported MSI language")
    root = Path(msi_dir)
    actions = root / "Package/Fragments/CustomActions.wxs"
    text = actions.read_text(encoding="utf-8")
    text, count = re.subn(r'(<CustomAction\s+Id="CreateStartService"\s[^>]*Return=")ignore(")', r'\1check\2', text)
    if not count and not re.search(r'<CustomAction\s+Id="CreateStartService"\s[^>]*Return="check"', text):
        raise RuntimeError("Cannot locate MSI service start action")
    actions.write_text(text, encoding="utf-8")

    cpp = root / "CustomActions/CustomActions.cpp"
    text = cpp.read_text(encoding="utf-8")
    start = text.index('UINT __stdcall CreateStartService(')
    end = text.index('void TryStopDeleteServiceByShell', start)
    function = text[start:end]
    if '// DVForge: require running service' not in function:
        # Keep the existing create/start fallback; check its actual outcome.
        check = '''    // DVForge: require running service before reporting success.
    for (int attempt = 0; attempt < 60 && !IsServiceRunningW(svcName); ++attempt) {
        Sleep(500);
    }
    if (!IsServiceRunningW(svcName)) {
        hr = HRESULT_FROM_WIN32(ERROR_SERVICE_REQUEST_TIMEOUT);
        WcaLog(LOGMSG_STANDARD, "Service did not reach RUNNING within 30 seconds: %ls", svcName);
        PMSIHANDLE message = MsiCreateRecord(3);
        MsiRecordSetInteger(message, 1, 1920);
        MsiRecordSetStringW(message, 2, svcName);
        MsiRecordSetStringW(message, 3, svcName);
        MsiProcessMessage(hInstall, INSTALLMESSAGE_ERROR, message);
        goto LExit;
    }

'''
        if function.count('LExit:') != 1:
            raise RuntimeError("Unrecognized MSI service function")
        function = function.replace('LExit:', check + 'LExit:')
        function = function.replace('WcaLog(LOGMSG_STANDARD, "Failed to find binary : %ls", svcParams);',
                                    'hr = E_INVALIDARG;\n        WcaLog(LOGMSG_STANDARD, "Failed to find binary : %ls", svcParams);')
        text = text[:start] + function + text[end:]
        cpp.write_text(text, encoding="utf-8")

    package = root / "Package/Package.wxs"
    text = package.read_text(encoding="utf-8")
    if not re.search(r'<MajorUpgrade\b[^>]*IgnoreLanguage=', text):
        text = text.replace('<MajorUpgrade ', '<MajorUpgrade IgnoreLanguage="yes" ', 1)
    package.write_text(text, encoding="utf-8")
    # WiX matches upgrades across the previous English and new Italian packages.
    if culture == "it-it":
        assets = Path(__file__).with_name("msi_assets")
        includes = root / "Package/Includes.wxi"
        declaration = re.search(r'<\?define Product="([^"]+)"', includes.read_text(encoding="utf-8")) if includes.exists() else None
        product = escape(declaration.group(1) if declaration else "RustDesk", {'"': '&quot;'})
        for filename in ("Package.it-it.wxl", "WixExt_it-it.wxl"):
            # Shortcut names are not MSI formatted fields: resolve branding now.
            content = (assets / filename).read_text(encoding="utf-8").replace("[ProductName]", product)
            (root / "Package/Language" / filename).write_text(content, encoding="utf-8")
    return culture
