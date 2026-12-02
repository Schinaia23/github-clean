"""Install scoped Windows presence checks for an explicitly attended-only client."""
from pathlib import Path

MARKER = "// DVForge attended-only policy"
HEADER = '''// DVForge attended-only policy
#[cfg(windows)]
#[path = "attended_policy.rs"]
mod attended_policy;

#[cfg(windows)]
fn attended_user_available() -> bool {
    if crate::get_builtin_option("speddesk-attended-only") != "Y" {
        return true;
    }
    let username = crate::platform::windows::get_current_session_username();
    attended_policy::user_available(
        username.as_deref(),
        crate::platform::is_locked(),
        crate::platform::is_logon_ui().ok(),
    )
}

'''


def apply(source_dir, log=print):
    source = Path(source_dir)
    connection = source / "src/server/connection.rs"
    windows = source / "src/platform/windows.rs"
    text = connection.read_text(encoding="utf-8")
    platform = windows.read_text(encoding="utf-8")
    if MARKER not in text:
        edits = (
            ("    async fn on_open(&mut self, addr: SocketAddr) -> bool {\n",
             '''    async fn on_open(&mut self, addr: SocketAddr) -> bool {
        #[cfg(windows)]
        if !attended_user_available() {
            self.send_login_error("Attended access requires an unlocked user session").await;
            return false;
        }
'''),
            ("    async fn send_logon_response_and_keep_alive(&mut self) -> bool {\n",
             '''    async fn send_logon_response_and_keep_alive(&mut self) -> bool {
        #[cfg(windows)]
        if !attended_user_available() {
            self.send_login_error("Attended access requires an unlocked user session").await;
            return false;
        }
'''),
            ("                _ = second_timer.tick() => {\n",
             '''                _ = second_timer.tick() => {
                    #[cfg(windows)]
                    if !attended_user_available() {
                        conn.send_close_reason_no_retry("Attended session ended: user locked or signed out").await;
                        conn.on_close("attended user unavailable", true).await;
                        break;
                    }
'''),
            ('            log::info!("Running port forwarding loop");\n',
             '''            log::info!("Running port forwarding loop");
            let mut attended_timer = crate::rustdesk_interval(time::interval(Duration::from_secs(1)));
'''),
            ("                    res = forward.next() => {\n",
             '''                    _ = attended_timer.tick() => {
                        #[cfg(windows)]
                        if !attended_user_available() {
                            bail!("Attended session ended: user locked or signed out");
                        }
                    },
                    res = forward.next() => {
'''),
        )
        for old, new in edits:
            if text.count(old) != 1:
                raise RuntimeError("Cannot safely patch attended-only connection guard")
            text = text.replace(old, new, 1)
        text = HEADER + text
    for required in ("if !attended_user_available() {", "_ = attended_timer.tick() =>"):
        if required not in text:
            raise RuntimeError("Incomplete attended-only connection guard")
    if text.count("if !attended_user_available() {") != 4:
        raise RuntimeError("Incomplete attended-only guard coverage")
    old = "fn get_current_session_username() -> Option<String> {"
    new = "pub(crate) fn get_current_session_username() -> Option<String> {"
    if new not in platform:
        if platform.count(old) != 1:
            raise RuntimeError("Cannot safely expose Windows session state")
        platform = platform.replace(old, new, 1)
    policy = Path(__file__).with_name("attended_assets") / "attended_policy.rs"
    # Validate every edit before changing the source tree.
    for path, content in ((connection, text), (windows, platform),
                          (connection.with_name("attended_policy.rs"), policy.read_text(encoding="utf-8"))):
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
    log("  Attended-only Windows checks: admission, approval, active session and tunnel")
