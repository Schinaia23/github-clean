"""Apply the Windows Server enrollment and mandatory connection-MFA checks."""
from pathlib import Path


def apply(source_dir, log=print):
    root = Path(source_dir)
    assets = Path(__file__).with_name("server_assets")
    edits = {}

    def change(relative, old, new, marker):
        path = root / relative
        text = edits.get(path, path.read_text(encoding="utf-8"))
        if marker not in text:
            if text.count(old) != 1:
                raise RuntimeError("Cannot safely patch Server profile: " + relative)
            text = text.replace(old, new, 1)
        edits[path] = text

    change("src/lib.rs", "mod auth_2fa;", "mod auth_2fa;\n#[cfg(windows)]\npub mod server_profile;", "pub mod server_profile;")
    for signature in ("    async fn on_open(&mut self, addr: SocketAddr) -> bool {\n",
                      "    async fn send_logon_response_and_keep_alive(&mut self) -> bool {\n"):
        marker = signature + "        // DVForge Server enrollment gate"
        change("src/server/connection.rs", signature, signature + '''        // DVForge Server enrollment gate
        #[cfg(windows)]
        if !crate::server_profile::ready() {
            self.send_login_error("Server enrollment requires a unique password and connection MFA").await;
            return false;
        }
''', marker)
    old = "        if self.require_2fa.is_some() && !self.is_recent_session(true) && !self.from_switch {"
    change("src/server/connection.rs", old, '''        // DVForge Server: no trusted-device/session shortcut replaces fresh connection MFA.
        #[cfg(windows)]
        let server_mfa = crate::server_profile::enabled();
        #[cfg(not(windows))]
        let server_mfa = false;
        if server_mfa && self.require_2fa.is_none() && self.conn_audit_two_factor != ConnAuditTwoFactor::Totp {
            self.require_2fa = crate::auth_2fa::get_2fa(None);
        }
        if self.require_2fa.is_some() && (server_mfa || (!self.is_recent_session(true) && !self.from_switch)) {''', "let server_mfa =")
    change("src/server/connection.rs", "        if let Some(keep_alive) = self.prepare_terminal_login_for_authorization().await {", '''        // DVForge Server: require BOTH validated factors before authorization.
        #[cfg(windows)]
        if !crate::server_profile::authentication_complete(
            self.conn_audit_primary_auth == ConnAuditPrimaryAuth::PermanentPassword,
            self.conn_audit_two_factor == ConnAuditTwoFactor::Totp,
        ) {
            self.send_login_error("Server requires permanent password and fresh connection MFA").await;
            return false;
        }
        if let Some(keep_alive) = self.prepare_terminal_login_for_authorization().await {''', "// DVForge Server: require BOTH validated factors")
    change("src/server/connection.rs", "        } else if let Some(message::Union::Auth2fa(tfa)) = msg.union {", '''        } else if let Some(message::Union::Auth2fa(tfa)) = msg.union {
            // DVForge Server: OTP is accepted only after the permanent password.
            #[cfg(windows)]
            if crate::server_profile::enabled()
                && self.conn_audit_primary_auth != ConnAuditPrimaryAuth::PermanentPassword
            {
                self.send_login_error(crate::client::LOGIN_MSG_PASSWORD_WRONG).await;
                return false;
            }''', "// DVForge Server: OTP is accepted only after")
    change("src/server/connection.rs", "                _ = second_timer.tick() => {\n", '''                _ = second_timer.tick() => {
                    // DVForge Server: revoke active sessions if credentials/enrollment change.
                    #[cfg(windows)]
                    if !crate::server_profile::ready() {
                        conn.send_close_reason_no_retry("Server enrollment changed").await;
                        conn.on_close("server enrollment changed", true).await;
                        break;
                    }
''', "// DVForge Server: revoke active sessions")

    change("src/ipc.rs", '                if name == "id" {\n                    value = Some(Config::get_id());', '''                #[cfg(windows)]
                if name == "speddesk-server-status" {
                    allow_err!(stream.send(&Data::Config((name, Some(crate::server_profile::status().to_string())))).await);
                    return;
                }
                if name == "id" {
                    value = Some(Config::get_id());''', 'if name == "speddesk-server-status"')
    change("src/ipc.rs", "            Some(value) => {\n                let mut updated = true;", '''            Some(value) => {
                // DVForge Server enrollment ACK contains no credentials.
                #[cfg(windows)]
                if name == "speddesk-server-enroll" {
                    let ack = if crate::server_profile::enroll(&value) { "Y" } else { "N" };
                    allow_err!(stream.send(&Data::Config((name, Some(ack.to_owned())))).await);
                    return;
                }
                let mut updated = true;''', "// DVForge Server enrollment ACK")
    change("src/ipc.rs", "                        updated = Config::set_permanent_password(&value);", '''                        // DVForge Server: reject short/reused passwords and require explicit enrollment.
                        #[cfg(windows)]
                        let allowed = !crate::server_profile::enabled() || crate::server_profile::password_allowed(&value);
                        #[cfg(not(windows))]
                        let allowed = true;
                        updated = allowed && Config::set_permanent_password(&value);
                        #[cfg(windows)]
                        if updated && crate::server_profile::enabled() {
                            crate::server_profile::password_written();
                        }''', "// DVForge Server: reject short/reused passwords")
    change("src/ipc.rs", '''    c.send_config(name, value).await?;
    Ok(())
}''', '''    c.send_config(name, value).await?;
    // DVForge Server enrollment must be acknowledged by the actual service.
    if name == "speddesk-server-enroll" {
        match c.next_timeout(5_000).await? {
            Some(Data::Config((key, Some(ack)))) if key == name && ack == "Y" => {},
            _ => bail!("Server enrollment was not acknowledged"),
        }
    }
    Ok(())
}''', "// DVForge Server enrollment must be acknowledged")
    change("src/core_main.rs", '        } else if args[0] == "--password" {', '''        } else if args[0] == "--speddesk-server-status" || args[0] == "--speddesk-server-enroll" {
            #[cfg(windows)]
            {
                if !crate::platform::is_installed() || !is_root() {
                    eprintln!("Installazione e privilegi amministrativi richiesti.");
                    std::process::exit(2);
                }
                crate::server_profile::command(args[0] == "--speddesk-server-enroll");
            }
            return None;
        } else if args[0] == "--password" {''', 'args[0] == "--speddesk-server-status"')

    for name in ("server_profile.rs", "server_policy.rs"):
        edits[root / "src" / name] = (assets / name).read_text(encoding="utf-8")
    for path, text in edits.items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    log("  Server profile: mandatory enrollment, per-device password and fresh connection MFA")
