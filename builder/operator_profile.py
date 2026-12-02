"""Isolated Windows operator identity and outgoing-only build policy."""
from pathlib import Path
import re
import uuid

IDENTITY = "SpedDeskOperatore"
DISPLAY = "SpedDesk Operatore"
UPGRADE_CODE = str(uuid.uuid5(uuid.NAMESPACE_OID, IDENTITY + ".exe"))


def make_profile(base):
    # Allowlist: never copy web sessions, signing material or access credentials.
    fields = ("serverIP", "key", "apiServer", "compname", "iconFile", "logoFile",
              "themeColor", "themeSurfaceLight", "themeSurfaceDark", "themeMeColor",
              "theme", "themeDorO", "urlLink", "downloadLink")
    cfg = {key: base[key] for key in fields if key in base}
    cfg.update(appname=DISPLAY, exename=IDENTITY, clientIdentity=IDENTITY,
               operatorOnly=True, direction="outgoing", settings="settingsY",
               installation="installationY", msiLanguage="it-it",
               apiServer="https://assistenza.spedicati.com", clientLanguage="it",
               clientLanguageMode="override", enableKeyboard=True,
               enableClipboard=True, enableFileTransfer=True, permissionsType="custom",
               defaultManual="view-only=N\ndisable-clipboard=N\nenable-file-copy-paste=Y\none-way-file-transfer=N",
               overrideManual="hide-tray=N\nspeddesk-attended-only=N\nspeddesk-server-hardened=N")
    return cfg


def apply(source_dir, log=print):
    root = Path(source_dir)

    def replace(relative, old, new):
        path = root / relative
        text = path.read_text(encoding="utf-8")
        if new in text:
            return
        if text.count(old) != 1:
            raise RuntimeError("Cannot safely apply operator patch: " + relative + " / " + old[:55])
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def function(relative, signature, body):
        path = root / relative
        text = path.read_text(encoding="utf-8")
        start = text.index(signature)
        brace = text.index("{", start)
        # These small functions contain no braces inside string literals.
        depth, end = 1, brace + 1
        while depth:
            depth += (text[end] == "{") - (text[end] == "}")
            end += 1
        updated = text[:brace+1] + "\n" + body + "\n" + text[end-1:]
        if updated != text:
            path.write_text(updated, encoding="utf-8")

    config = "libs/hbb_common/src/config.rs"
    replace(config, 'RwLock::new("RustDesk".to_owned())', f'RwLock::new("{IDENTITY}".to_owned())')
    function(config, "pub fn is_incoming_only() -> bool", "    false // SpedDesk operator build")
    function(config, "pub fn is_outgoing_only() -> bool", "    true // SpedDesk operator build: enforced independently of custom_.txt")
    function("src/common.rs", "pub fn get_app_name() -> String", f'    "{IDENTITY}".to_owned()')
    replace("src/common.rs", "*config::APP_NAME.write().unwrap() = app_name.to_owned();",
            f'*config::APP_NAME.write().unwrap() = "{IDENTITY}".to_owned(); // operator identity cannot be replaced by a payload')
    function("src/flutter_ffi.rs", "pub fn main_get_app_name_sync() -> SyncReturn<String>",
             f'    SyncReturn("{DISPLAY}".to_owned())')
    replace("src/rendezvous_mediator.rs", '''        crate::test_nat_type();
        if config::is_outgoing_only() {
            loop {
                sleep(1.).await;
            }
        }
        crate::hbbs_http::sync::start();''', '''        crate::test_nat_type();
        // SpedDesk operator: portal presence is independent of hosting sessions.
        crate::hbbs_http::sync::start();
        log::info!("SpedDesk operator portal presence sync initialized");
        if config::is_outgoing_only() {
            loop {
                sleep(1.).await;
            }
        }''')
    replace("src/hbbs_http/sync.rs", '''                if config::option2bool("stop-service", &Config::get_option("stop-service")) {
                    continue;
                }''', '''                // SpedDesk operator: stopping the host must not stop portal inventory.
                if config::option2bool("stop-service", &Config::get_option("stop-service"))
                    && !config::is_outgoing_only()
                {
                    continue;
                }''')
    for signature in ("    async fn on_open(&mut self, addr: SocketAddr) -> bool {\n",
                      "    async fn send_logon_response_and_keep_alive(&mut self) -> bool {\n"):
        replace("src/server/connection.rs", signature, signature + '''        // SpedDesk operator: reject incoming sessions at the engine boundary.
        if hbb_common::config::is_outgoing_only() {
            self.send_login_error("SpedDesk Operatore does not accept incoming connections").await;
            return false;
        }
''')

    windows = "src/platform/windows.rs"
    function(windows, "fn get_valid_subkey() -> String", '''    // Operator installation never adopts a legacy RustDesk/SpedDesk entry.
    let name = crate::get_app_name();
    let subkey = get_subkey(&name, true);
    if !get_reg_of(&subkey, "InstallLocation").is_empty() { return subkey; }
    get_subkey(&name, false)''')
    # The operator never installs or removes shared printer/display drivers/certs.
    replace(windows, 'let install_printer = options.contains("printer") && is_win_10_or_greater();',
            'let install_printer = false; // SpedDesk operator has no host printer driver')
    path = root / windows
    text = path.read_text(encoding="utf-8")
    text = re.sub(r'    let install_remote_printer = if install_printer \{.*?\n    \};',
                  '    let install_remote_printer = String::new(); // operator: no shared driver changes', text, count=1, flags=re.S)
    text = text.replace('uninstall_amyuni_idd=get_uninstall_amyuni_idd(),', 'uninstall_amyuni_idd="", // operator: preserve shared display driver')
    text = text.replace('uninstall_cert_cmd = format!("\\\"{}\\\" --uninstall-cert", exe_path);',
                        '// Operator preserves shared certificates.')
    text = text.replace('if uninstall_printer {', 'if false && uninstall_printer { // operator preserves shared printer')
    text = text.replace('.join("RustDesk")', '.join("SpedDeskOperatore")')
    text = text.replace('.join("RustDeskCustomClientStaging")', '.join("SpedDeskOperatoreStaging")')
    text = '\n'.join(line for line in text.split('\n') if not (
        'netsh advfirewall firewall add rule' in line or
        ('reg add HKEY_LOCAL_MACHINE' in line and 'SoftwareSASGeneration' in line)))
    path.write_text(text, encoding="utf-8")

    # No cross-variant broker taskkill, including portable extraction.
    for relative in (windows, "src/privacy_mode/win_topmost_window.rs", "libs/portable/src/main.rs"):
        path = root / relative
        text = path.read_text(encoding="utf-8").replace("RuntimeBroker_rustdesk.exe", "RuntimeBroker_speddeskoperatore.exe")
        path.write_text(text, encoding="utf-8")
    replace("libs/portable/src/main.rs", 'const APP_PREFIX: &str = "rustdesk";',
            'const APP_PREFIX: &str = "speddeskoperatore";')
    replace("flutter/windows/CMakeLists.txt", 'set(BINARY_NAME "SpedDesk")', f'set(BINARY_NAME "{IDENTITY}")')
    path = root / "flutter/windows/runner/Runner.rc"
    text = path.read_text(encoding="utf-8").replace('"SpedDesk.exe"', f'"{IDENTITY}.exe"').replace('"SpedDesk"', f'"{IDENTITY}"').replace('"SpedicatiRMM"', f'"{DISPLAY}"')
    path.write_text(text, encoding="utf-8")
    replace("flutter/windows/runner/main.cpp", '  // Uri links dispatch',
            f'  app_name = L"{DISPLAY}"; // display title; registry/IPC identity remains {IDENTITY}\n\n  // Uri links dispatch')
    replace("src/core_main.rs", '''            &crate::platform::FLUTTER_RUNNER_WIN32_WINDOW_CLASS,
            &crate::get_app_name(),''', f'''            &crate::platform::FLUTTER_RUNNER_WIN32_WINDOW_CLASS,
            "{DISPLAY}", // operator window title, not the configuration identity''')
    for relative in ("Cargo.toml", "libs/portable/Cargo.toml"):
        path = root / relative
        text = path.read_text(encoding="utf-8").replace('"SpedicatiRMM"', f'"{DISPLAY}"').replace('"SpedDesk.exe"', f'"{IDENTITY}.exe"')
        path.write_text(text, encoding="utf-8")
    log("Operator: distinct identity, outgoing-only engine, isolated portable and installer")


def prepare_msi(msi_dir):
    """Run after preprocess: stable operator components; no shared host actions."""
    root = Path(msi_dir) / "Package"
    properties = root / "Fragments/AddRemoveProperties.wxs"
    text = properties.read_text(encoding="utf-8")
    prop = '<Property Id="CC_CONNECTION_TYPE" Value="outgoing" />'
    if 'Id="CC_CONNECTION_TYPE"' in text:
        text = re.sub(r'<Property\s+Id="CC_CONNECTION_TYPE"[^>]*/>', prop, text)
    else:
        text = text.replace('</Fragment>', prop + '\n</Fragment>', 1)
    properties.write_text(text, encoding="utf-8")
    for path in root.rglob("*.wxs"):
        text = path.read_text(encoding="utf-8")
        # Stable within operator family, disjoint from every source GUID.
        def component(match):
            block = match.group(0)
            opening = block.split('>', 1)[0]
            identity = re.search(r'\bId="([^"]+)"', opening)
            if identity:
                key = identity.group(1)
            else:
                source = re.search(r'<File\b[^>]*Source="([^"]+)"', block)
                subdir = re.search(r'\bSubdirectory="([^"]+)"', opening)
                if not source:
                    raise RuntimeError("Cannot determine stable operator component")
                key = (subdir.group(1) if subdir else '') + '/' + source.group(1).replace('\\', '/').split('/')[-1]
            guid = str(uuid.uuid5(uuid.UUID(UPGRADE_CODE), path.relative_to(root).as_posix() + ':' + key))
            return re.sub(r'Guid="[^"]+"', 'Guid="' + guid + '"', block, count=1)
        text = re.sub(r'<Component\b[^>]*>.*?</Component>', component, text, flags=re.S)
        # Do not touch machine-wide host facilities on install or uninstall.
        actions = ('CreateStartService', 'TryStopDeleteService', 'AddFirewallRules', 'RemoveFirewallRules',
                   'AddRegSoftwareSASGeneration', 'InstallPrinter', 'UninstallPrinter', 'RemoveAmyuniIdd',
                   'TerminateBrokers', 'LaunchAppTray')
        text = re.sub(r'<Custom\s+Action="([^"]+)"[^>]*/>', lambda match:
            '' if match.group(1).split('.')[0] in actions else match.group(0), text)
        path.write_text(text, encoding="utf-8")
    includes = root / "Includes.wxi"
    text = includes.read_text(encoding="utf-8")
    text = re.sub(r'(<\?define UpgradeCode\s*=\s*")[^"]+', r'\g<1>' + UPGRADE_CODE, text)
    includes.write_text(text, encoding="utf-8")
    package = root / "Package.wxs"
    text = package.read_text(encoding="utf-8").replace('Name="$(var.Product)" Version=', f'Name="{DISPLAY}" Version=', 1)
    package.write_text(text, encoding="utf-8")
    for path in (root/"Language").glob("*.wxl"):
        text = path.read_text(encoding="utf-8").replace(IDENTITY, DISPLAY).replace('SpedicatiRMM', DISPLAY)
        text = re.sub(r'\bSpedDesk\b(?! Operatore)', DISPLAY, text)
        path.write_text(text, encoding="utf-8")
