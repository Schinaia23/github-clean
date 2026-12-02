"""
config_gen.py — turn a RustDesk.json config dict into the CUSTOM_* values and
the base64 `custom_.txt` payload, exactly like scripts/load-config.py did for
GitHub Actions (which emitted them into $GITHUB_ENV).

Keeping this a faithful port matters: the base64 payload is what gets written to
custom_.txt and (on Android) embedded into the native code. See SKILL.md §4.1.
"""

import base64
import json
import os
import re


def _b(val):
    return "true" if val in (True, "on") else "false"


def _hex(val):
    """Normalize a #RRGGBB / RRGGBB string, or '' if missing/invalid."""
    s = (val or "").strip()
    if s.startswith("#"):
        s = s[1:]
    if re.fullmatch(r"[0-9A-Fa-f]{6}", s):
        return "#" + s.upper()
    return ""


def _theme_mode(val):
    v = (val or "system").strip().lower()
    return v if v in ("system", "light", "dark") else "system"


def _theme_doro(val):
    v = (val or "default").strip().lower()
    return v if v in ("default", "override") else "default"


STOCK_ANDROID_APP_ID = "com.carriez.flutter_hbb"


def _android_id_segment(s, fallback="app"):
    """One applicationId segment: lowercase [a-z0-9], must start with a letter."""
    s = re.sub(r"[^a-z0-9]", "", (s or "").strip().lower())
    if not s:
        return fallback
    if s[0].isdigit():
        s = "a" + s
    return s


def derive_android_app_id(appname, compname=""):
    """Build a Play-safe id from brand so the APK does not collide with stock RustDesk.

    App=company "Out" → com.out.client
    App "Out", company "Acme" → com.acme.out
    App "RustDesk" → stock com.carriez.flutter_hbb
    """
    app = _android_id_segment(appname, "client")
    if app == "rustdesk":
        return STOCK_ANDROID_APP_ID
    comp = _android_id_segment(compname, "") if (compname or "").strip() else ""
    if not comp or comp == app:
        return f"com.{app}.client"
    return f"com.{comp}.{app}"


def resolve_android_app_id(raw, appname="", compname=""):
    """Normalize a user-supplied id, or derive one when blank.

    Hyphens are stripped (illegal in applicationId). A single segment is
    expanded to com.<seg>.client so it always contains a dot.
    """
    raw = (raw or "").strip()
    if not raw:
        return derive_android_app_id(appname, compname)
    parts = [_android_id_segment(p, "") for p in raw.lower().replace("-", ".").split(".")]
    parts = [p for p in parts if p]
    if len(parts) == 1:
        return f"com.{parts[0]}.client"
    if len(parts) < 2:
        return derive_android_app_id(appname, compname)
    return ".".join(parts)


def _project_root() -> str:
    """Repo root (parent of builder/)."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resolve_branding_path(path: str, kind: str = "icon") -> str:
    """Resolve icon/logo path so branding survives moves and broken absolutes.

    Tries, in order:
      1. path as-is if it exists (absolute or cwd-relative)
      2. path relative to the project root
      3. basename under workspace/branding/ (upload location)
      4. kind.png / kind.svg under workspace/branding/

    Returns the first existing path, or the original string if nothing matches
    (caller still logs 'not found').
    """
    if not path or not str(path).strip():
        return ""
    path = str(path).strip()
    root = _project_root()
    branding = os.path.join(root, "workspace", "branding")
    candidates = []
    if os.path.isabs(path):
        candidates.append(path)
        # Broken absolute paths (e.g. corrupted separators) still have a
        # useful basename that matches the uploaded file under branding/.
        candidates.append(os.path.join(branding, os.path.basename(path)))
    else:
        candidates.append(os.path.abspath(path))
        candidates.append(os.path.join(root, path))
        candidates.append(os.path.join(branding, os.path.basename(path)))
    # Default upload names from app.py: icon.png / logo.png
    for ext in (".png", ".svg", ".ico", ".jpg", ".jpeg"):
        candidates.append(os.path.join(branding, f"{kind}{ext}"))

    seen = set()
    for c in candidates:
        if not c or c in seen:
            continue
        seen.add(c)
        if os.path.isfile(c):
            return os.path.abspath(c)
    return path


# Files that must travel with a farm job. Paths stay in the JSON for local
# builds; *base64 blobs are what a remote worker writes to its own disk.
# Developer ID / Keychain identities cannot be embedded — only files.
PORTABLE_ASSETS = (
    # path_key, blob_key, dest_dir relative to project root, default stem
    ("iconFile", "iconbase64", "workspace/branding", "icon"),
    ("logoFile", "logobase64", "workspace/branding", "logo"),
    ("signWinPfx", "signWinPfxBase64", "workspace/signing", "windows"),
    ("signAndroidKeystore", "signAndroidKeystoreBase64", "workspace/signing", "android"),
    ("signMacP12", "signMacP12Base64", "workspace/signing", "macos"),
    ("signMacNotaryKey", "signMacNotaryKeyBase64", "workspace/signing", "notary-api-key"),
)
_PORTABLE_EXTS = {
    ".png", ".jpg", ".jpeg", ".svg", ".ico",
    ".pfx", ".p12", ".jks", ".keystore", ".json", ".p8",
}
MAX_PORTABLE_BYTES = 8 * 1024 * 1024


def _safe_ext(path, fallback):
    ext = os.path.splitext(path or "")[1].lower()
    return ext if ext in _PORTABLE_EXTS else fallback


def _asset_stem(cfg):
    name = (cfg.get("appname") or cfg.get("exename") or "app").strip() or "app"
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-._") or "app"
    return name


def _resolve_cfg_file(raw, root, kind="", allowed_roots=None):
    """Find a path key relative to *root* first (not the process cwd)."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    candidates = []
    if os.path.isabs(raw):
        candidates.append(raw)
    else:
        candidates.append(os.path.join(root, raw.replace("/", os.sep)))
    if kind in ("icon", "logo"):
        branding = os.path.join(root, "workspace", "branding")
        candidates.append(os.path.join(branding, os.path.basename(raw)))
        for ext in (".png", ".svg", ".ico", ".jpg", ".jpeg"):
            candidates.append(os.path.join(branding, kind + ext))
    allowed = None
    if allowed_roots is not None:
        allowed = [os.path.realpath(p) for p in allowed_roots]
    seen = set()
    for c in candidates:
        if not c or c in seen:
            continue
        seen.add(c)
        real = os.path.realpath(c)
        if allowed is not None:
            def _inside(root_dir):
                try:
                    return os.path.commonpath((real, root_dir)) == root_dir
                except ValueError:
                    return False
            if not any(_inside(root_dir) for root_dir in allowed):
                continue
        if os.path.isfile(real):
            return os.path.abspath(real)
    return ""


def pack_portable(cfg, root=None, allowed_roots=None):
    """Embed icon/logo/signing file bytes into cfg[*base64]. Mutates cfg.

    Skips a key when a blob is already present. Returns list of packed keys.
    """
    if not isinstance(cfg, dict):
        return []
    root = root or _project_root()
    packed = []
    for path_key, blob_key, _dest, kind in PORTABLE_ASSETS:
        blob = cfg.get(blob_key)
        if isinstance(blob, str) and len(blob.strip()) > 20:
            packed.append(path_key)
            continue
        kind_hint = kind if kind in ("icon", "logo") else ""
        fp = _resolve_cfg_file(cfg.get(path_key) or "", root, kind_hint,
                               allowed_roots=allowed_roots)
        if not fp:
            continue
        try:
            size = os.path.getsize(fp)
        except OSError:
            continue
        if size <= 0 or size > MAX_PORTABLE_BYTES:
            continue
        with open(fp, "rb") as f:
            cfg[blob_key] = base64.b64encode(f.read()).decode("ascii")
        packed.append(path_key)
    return packed


def unpack_portable(cfg, root=None):
    """Write *base64 blobs to this machine's workspace/ and point path keys at them.

    Returns list of relative paths written. Developer ID names are left as-is.
    """
    if not isinstance(cfg, dict):
        return []
    root = root or _project_root()
    written = []
    stem = _asset_stem(cfg)
    for path_key, blob_key, dest_rel, kind in PORTABLE_ASSETS:
        blob = cfg.get(blob_key)
        if not isinstance(blob, str):
            continue
        blob = "".join(blob.split())
        if len(blob) < 20:
            continue
        try:
            raw = base64.b64decode(blob)
        except Exception:
            continue
        if not raw or len(raw) > MAX_PORTABLE_BYTES:
            continue
        fallback = ".png" if kind in ("icon", "logo") else ".p12"
        if kind == "android":
            fallback = ".jks"
        if kind == "notary-api-key":
            fallback = ".p8"
        ext = _safe_ext(cfg.get(path_key) or "", fallback)
        dest_dir = os.path.join(root, dest_rel.replace("/", os.sep))
        os.makedirs(dest_dir, exist_ok=True)
        name = (kind + ext) if kind in ("icon", "logo") else (stem + ext)
        if kind == "windows" and ext not in (".pfx", ".p12"):
            name = stem + ".pfx"
        dest = os.path.join(dest_dir, name)
        tmp = dest + ".tmp"
        with open(tmp, "wb") as f:
            f.write(raw)
        os.replace(tmp, dest)
        rel = os.path.relpath(dest, root).replace("\\", "/")
        cfg[path_key] = rel
        written.append(rel)
    return written


def portable_summary(cfg):
    """Which assets are embedded (no bytes). Safe to put on /stats-like APIs."""
    out = []
    if not isinstance(cfg, dict):
        return out
    for path_key, blob_key, _d, _k in PORTABLE_ASSETS:
        blob = cfg.get(blob_key)
        n = len(blob) if isinstance(blob, str) else 0
        if n > 20:
            # base64 is 4/3 of file size
            out.append({"key": path_key, "bytes": n * 3 // 4,
                        "path": cfg.get(path_key) or ""})
    return out


def config_for_api(cfg):
    """Drop large blobs so the Config tab does not download megabytes."""
    if not isinstance(cfg, dict):
        return cfg
    out = dict(cfg)
    embedded = []
    for path_key, blob_key, _d, _k in PORTABLE_ASSETS:
        blob = out.get(blob_key)
        if isinstance(blob, str) and len(blob) > 200:
            out[blob_key] = ""
            embedded.append(path_key)
    if embedded:
        out["portableAssets"] = embedded
    return out


def build_custom_env(cfg: dict) -> dict:
    """Return the full CUSTOM_* mapping (strings), mirroring load-config.py."""
    d = cfg

    appname = d.get("appname", d.get("exename", "RustDesk"))
    filename = d.get("exename", appname)
    compname = d.get("compname", "")
    server = d.get("serverIP", "rs-ny.rustdesk.com")
    key = d.get("key", "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw=")
    api = d.get("apiServer", "")
    if not api:
        api = f"https://{server}/"
    url_link = d.get("urlLink", "") or "https://rustdesk.com"
    download_link = d.get("downloadLink", "") or "https://rustdesk.com/download"
    android_app_id = resolve_android_app_id(
        d.get("androidappid", "") or "", appname, compname)
    slogan = d.get("slogan", "") or ""
    icon_file = resolve_branding_path(d.get("iconFile", "") or "", "icon")
    logo_file = resolve_branding_path(d.get("logoFile", "") or "", "logo")
    theme_color = _hex(d.get("themeColor", "") or "")
    theme_surface_light = _hex(d.get("themeSurfaceLight", "") or "")
    theme_surface_dark = _hex(d.get("themeSurfaceDark", "") or "")
    theme_me_color = _hex(d.get("themeMeColor", "") or "")
    theme_mode = _theme_mode(d.get("theme", "system"))
    theme_doro = _theme_doro(d.get("themeDorO", "default"))

    env = {
        "CUSTOM_APPNAME": appname,
        "CUSTOM_FILENAME": filename,
        "CUSTOM_COMPNAME": compname,
        "CUSTOM_SERVER": server,
        "CUSTOM_KEY": key,
        "CUSTOM_API_SERVER": api,
        "CUSTOM_URL_LINK": url_link,
        "CUSTOM_DOWNLOAD_LINK": download_link,
        "CUSTOM_ANDROID_APP_ID": android_app_id,
        "CUSTOM_SLOGAN": slogan,
        "CUSTOM_ICON_FILE": icon_file,
        "CUSTOM_LOGO_FILE": logo_file,
        "CUSTOM_THEME_COLOR": theme_color,
        "CUSTOM_THEME_SURFACE_LIGHT": theme_surface_light,
        "CUSTOM_THEME_SURFACE_DARK": theme_surface_dark,
        "CUSTOM_THEME_ME_COLOR": theme_me_color,
        "CUSTOM_THEME_MODE": theme_mode,
        "CUSTOM_THEME_DORO": theme_doro,
        "CUSTOM_DELAY_FIX": _b(d.get("delayFix", False)),
        "CUSTOM_HIDE_CM": _b(d.get("hidecm", False)),
        "CUSTOM_ATTENDED_ONLY": _b(d.get("attendedOnly", False)),
        "CUSTOM_SERVER_HARDENED": _b(d.get("serverHardened", False)),
        "CUSTOM_OPERATOR_ONLY": _b(d.get("operatorOnly", False)),
        "CUSTOM_X_OFFLINE": _b(d.get("xOffline", False)),
        "CUSTOM_REMOVE_NEW_VERSION_NOTIF": _b(d.get("removeNewVersionNotif", False)),
    }

    # ---- permissions / custom.txt payload ----
    custom = {}

    direction = d.get("direction", "both")
    if direction.lower() not in ("both",):
        custom["conn-type"] = direction.lower()

    if d.get("installation", "installationY") == "installationN":
        custom["disable-installation"] = "Y"
    if d.get("settings", "settingsY") == "settingsN":
        custom["disable-settings"] = "Y"

    identity = (d.get("clientIdentity") or appname).strip()
    if d.get("clientIdentity") and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", identity):
        raise ValueError("Invalid internal client identity")
    env["CUSTOM_CLIENT_IDENTITY"] = identity
    if identity:
        custom["app-name"] = identity

    perm_pass = d.get("permanentPassword", "")
    if perm_pass:
        custom["password"] = perm_pass

    custom["enable-lan-discovery"] = "N" if d.get("denyLan", False) else "Y"
    custom["allow-auto-disconnect"] = "Y" if d.get("autoClose", False) else "N"

    hidecm = d.get("hidecm", False)
    ds = {}
    perm_fields = {
        "enable-keyboard": d.get("enableKeyboard", False),
        "enable-clipboard": d.get("enableClipboard", False),
        "enable-file-transfer": d.get("enableFileTransfer", False),
        "enable-audio": d.get("enableAudio", False),
        "enable-tunnel": d.get("enableTCP", False),
        "enable-remote-restart": d.get("enableRemoteRestart", False),
        "enable-record-session": d.get("enableRecording", False),
        "enable-block-input": d.get("enableBlockingInput", False),
        "allow-remote-config-modification": d.get("enableRemoteModi", False),
        "enable-remote-printer": d.get("enablePrinter", False),
        "enable-camera": d.get("enableCamera", False),
        "enable-terminal": d.get("enableTerminal", False),
    }
    for k, v in perm_fields.items():
        ds[k] = "Y" if v in (True, "on") else "N"

    ds["approve-mode"] = d.get("passApproveMode", "password-click")
    ds["verification-method"] = "use-permanent-password" if hidecm else "use-both-passwords"
    ds["allow-hide-cm"] = "Y" if hidecm else "N"
    ds["access-mode"] = d.get("permissionsType", "custom")
    ds["direct-server"] = "Y" if d.get("enableDirectIP", False) else "N"
    ds["allow-remove-wallpaper"] = "Y" if d.get("removeWallpaper", False) else "N"

    custom["default-settings"] = ds
    custom["override-settings"] = {}

    # Appearance: RustDesk reads option key "theme" (light|dark|system).
    # override-settings locks the Settings UI via isOptionFixed("theme").
    dest = (custom["override-settings"]
            if theme_doro == "override"
            else custom["default-settings"])
    dest["theme"] = theme_mode

    for line in (d.get("defaultManual", "") or "").splitlines():
        line = line.strip()
        if "=" in line:
            k, value = line.split("=", 1)
            custom["default-settings"][k.strip()] = value.strip()

    for line in (d.get("overrideManual", "") or "").splitlines():
        line = line.strip()
        if "=" in line:
            k, value = line.split("=", 1)
            custom["override-settings"][k.strip()] = value.strip()

    method = d.get("verificationMethod", "inherit")
    if method != "inherit":
        if method not in ("use-both-passwords", "use-temporary-password", "use-permanent-password"):
            raise ValueError("Invalid password verification method")
        mode = d.get("verificationMethodMode", "default")
        if mode not in ("default", "override"):
            raise ValueError("Invalid password verification mode")
        custom["default-settings"]["verification-method"] = method
        custom["override-settings"].pop("verification-method", None)
        if mode == "override":
            custom["override-settings"]["verification-method"] = method

    # An explicit choice wins over legacy manual entries. Missing/"inherit"
    # preserves existing profiles without silently changing their language.
    language = d.get("clientLanguage", "inherit")
    if language != "inherit":
        if language not in ("", "it", "en", "de", "fr", "es", "pt", "ru", "zh-cn", "zh-tw", "ja", "ko"):
            raise ValueError("Unsupported client language")
        custom["default-settings"].pop("lang", None)
        custom["override-settings"].pop("lang", None)
        mode = d.get("clientLanguageMode", "default")
        if mode not in ("default", "override"):
            raise ValueError("Unsupported client language mode")
        custom[mode + "-settings"]["lang"] = language

    if env["CUSTOM_OPERATOR_ONLY"] == "true":
        if perm_pass or d.get("attendedOnly") or d.get("serverHardened"):
            raise ValueError("Operator profile cannot contain a password or host policy")
        from .operator_profile import IDENTITY
        if identity != IDENTITY or filename != IDENTITY:
            raise ValueError("Operator requires its own executable and client identity")
        custom["conn-type"] = "outgoing"
        custom["default-settings"].update({"view-only":"N", "disable-clipboard":"N",
            "enable-file-copy-paste":"Y", "one-way-file-transfer":"N",
            "enable-keyboard":"Y", "enable-clipboard":"Y", "enable-file-transfer":"Y"})
        custom["override-settings"].update({"speddesk-attended-only":"N", "speddesk-server-hardened":"N"})

    if env["CUSTOM_SERVER_HARDENED"] == "true":
        if perm_pass or env["CUSTOM_ATTENDED_ONLY"] == "true":
            raise ValueError("Server profile requires no embedded password and no attended-only policy")
        custom["override-settings"].update({
            "speddesk-server-hardened": "Y", "speddesk-attended-only": "N",
            "approve-mode": "password", "verification-method": "use-permanent-password",
            "hide-tray": "N", "allow-hide-cm": "N",
            "allow-only-conn-window-open": "N", "allow-logon-screen-password": "Y",
            "hide-security-settings": "N", "enable-trusted-devices": "N",
            "access-mode": "custom", "enable-keyboard": "Y", "enable-remote-restart": "Y",
            "enable-clipboard": "N", "enable-file-transfer": "N", "enable-audio": "N",
            "enable-tunnel": "N", "enable-record-session": "N", "enable-block-input": "N",
            "allow-remote-config-modification": "N", "enable-remote-printer": "N",
            "enable-camera": "N", "enable-terminal": "N",
        })

    if env["CUSTOM_ATTENDED_ONLY"] == "true":
        if perm_pass:
            raise ValueError("An attended-only profile cannot contain a permanent password")
        required = {
            "speddesk-attended-only": "Y",
            "approve-mode": "click",
            "verification-method": "use-temporary-password",
            "hide-tray": "N",
            "allow-hide-cm": "N",
            "allow-only-conn-window-open": "Y",
            "allow-logon-screen-password": "N",
            "access-mode": "custom",
            "enable-file-transfer": "Y",
            "one-way-file-transfer": "N",
        }
        custom["override-settings"].update(required)

    custom_json = json.dumps(custom)
    custom_b64 = base64.b64encode(custom_json.encode()).decode()

    env["CUSTOM_TXT"] = custom_json
    env["CUSTOM_B64"] = custom_b64
    return env

def config_status(path: str) -> dict:
    """Report whether the real config exists, or we're on the example fallback.
    Returns {"source": "config"|"example"|"missing", "path": <the path in use>,
             "expected": <where the real config should go>,
             "message": <human guidance, empty when source == "config">}.
    """
    expected = path
    if os.path.isfile(path):
        return {"source": "config", "path": path, "expected": expected,
                "message": ""}
    example = os.path.join(os.path.dirname(path), "RustDesk.example.json")
    if os.path.isfile(example):
        return {"source": "example", "path": example, "expected": expected,
                "message": (
                    "No RustDesk.json found — using RustDesk.example.json for "
                    f"now. To build with your own server/key/password, put your "
                    f"config file at:\n    {expected}\n"
                    "You can generate one at https://rdgen.crayoneater.org/ or "
                    "edit the Config tab and save.")}
    return {"source": "missing", "path": path, "expected": expected,
            "message": (
                "No config file found. Create one at:\n"
                f"    {expected}\n"
                "Generate it at https://rdgen.crayoneater.org/ (download as "
                "RustDesk.json), or fill in the Config tab and click Save.")}


def load_config(path: str) -> dict:
        # Prefer the user's real config; fall back to the shipped example so the
    # app still works out-of-the-box instead of throwing FileNotFoundError.
    # If neither exists, raise a message that says exactly where to put the file.
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    example = os.path.join(os.path.dirname(path), "RustDesk.example.json")
    if os.path.isfile(example):
        with open(example, encoding="utf-8") as f:
            return json.load(f)
    raise FileNotFoundError(
        "No RustDesk config found. Put your config at:\n"
        f"    {path}\n"
        "Generate one at https://rdgen.crayoneater.org/ (download as "
        "RustDesk.json), or use the Config tab in the app and click Save. "
        f"(A template also ships at {example}.)")


def save_config(path: str, cfg: dict, root=None):
    """Persist config. Unpack farm blobs onto this machine, then re-embed files."""
    if not isinstance(cfg, dict):
        raise ValueError("config must be an object")
    cfg = dict(cfg)
    root = root or _project_root()
    unpack_portable(cfg, root)
    pack_portable(cfg, root)
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)
    return cfg


if __name__ == "__main__":
    import sys
    cfg = load_config(sys.argv[1] if len(sys.argv) > 1 else "configs/RustDesk.json")
    env = build_custom_env(cfg)
    for k, v in env.items():
        print(f"{k}={v}")
