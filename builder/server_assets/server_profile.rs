use hbb_common::{config::{self, Config}, sha2::{Digest, Sha256}};
use serde_json::{json, Value};

#[path = "server_policy.rs"]
mod server_policy;
const PASSWORD_MARKER: &str = "speddesk-server-password-provisioned";
const ENROLLMENT_MARKER: &str = "speddesk-server-enrollment-v1";

pub fn enabled() -> bool {
    crate::get_builtin_option("speddesk-server-hardened") == "Y"
}

pub fn authentication_complete(permanent_password: bool, fresh_totp: bool) -> bool {
    !enabled() || server_policy::authenticated(permanent_password, fresh_totp)
}

fn password_fingerprint() -> Option<String> {
    let (storage, salt) = Config::get_local_permanent_password_storage_and_salt();
    if !config::local_permanent_password_storage_is_usable_for_auth(&storage, &salt) {
        return None;
    }
    let h1 = config::decode_permanent_password_h1_from_storage(&storage)?;
    let mut hash = Sha256::new();
    hash.update(b"SpedDesk-server-password-v1");
    hash.update(h1);
    hash.update(salt.as_bytes());
    hash.update(Config::get_id().as_bytes());
    Some(format!("{:x}", hash.finalize()))
}

fn enrollment_fingerprint() -> Option<String> {
    let password = password_fingerprint()?;
    crate::auth_2fa::get_2fa(None)?;
    let mut hash = Sha256::new();
    hash.update(b"SpedDesk-server-enrollment-v1");
    hash.update(password.as_bytes());
    hash.update(Config::get_option("2fa").as_bytes());
    Some(format!("{:x}", hash.finalize()))
}

pub fn password_allowed(password: &str) -> bool {
    let (storage, salt) = Config::get_local_permanent_password_storage_and_salt();
    let same = config::decode_permanent_password_h1_from_storage(&storage)
        .map_or(false, |old| old == config::compute_permanent_password_h1(password, &salt));
    server_policy::password_allowed(password.chars().count(), same)
}

pub fn password_written() {
    Config::set_option(PASSWORD_MARKER.to_owned(), password_fingerprint().unwrap_or_default());
    Config::set_option(ENROLLMENT_MARKER.to_owned(), String::new());
}

pub fn ready() -> bool {
    if !enabled() {
        return true;
    }
    let password = password_fingerprint();
    let enrolled = enrollment_fingerprint();
    server_policy::ready(
        password.is_some(),
        password.as_ref().map_or(false, |v| *v == Config::get_option(PASSWORD_MARKER)),
        crate::auth_2fa::get_2fa(None).is_some(),
        enrolled.as_ref().map_or(false, |v| *v == Config::get_option(ENROLLMENT_MARKER)),
    )
}

pub fn enroll(code: &str) -> bool {
    if !enabled() {
        return false;
    }
    let Some(password) = password_fingerprint() else { return false; };
    if password != Config::get_option(PASSWORD_MARKER) {
        return false;
    }
    let Some(totp) = crate::auth_2fa::get_2fa(None) else { return false; };
    if !totp.check_current(code).unwrap_or(false) {
        return false;
    }
    let Some(fingerprint) = enrollment_fingerprint() else { return false; };
    Config::set_option(ENROLLMENT_MARKER.to_owned(), fingerprint);
    ready()
}

pub fn status() -> Value {
    let password = password_fingerprint();
    json!({
        "server_profile": enabled(),
        "device_id": Config::get_id(),
        "password_set": password.is_some(),
        "password_provisioned": password.as_ref().map_or(false, |v| *v == Config::get_option(PASSWORD_MARKER)),
        "connection_mfa_configured": crate::auth_2fa::get_2fa(None).is_some(),
        "accepting_connections": enabled() && ready()
    })
}

pub fn command(enroll_device: bool) {
    use std::io::{Read, Write};
    let result = (|| -> hbb_common::ResultType<String> {
        if enroll_device {
            let mut code = String::new();
            std::io::stdin().take(128).read_to_string(&mut code)?;
            crate::ipc::set_config("speddesk-server-enroll", code.trim().to_owned())?;
        }
        crate::ipc::get_config("speddesk-server-status")?
            .ok_or_else(|| hbb_common::anyhow::anyhow!("Server status unavailable"))
    })();
    match result {
        Ok(status) => {
            println!("{}", status);
            let _ = std::io::stdout().flush();
            std::process::exit(0);
        }
        Err(_) => {
            eprintln!("Configurazione Server non confermata: verificare servizio, nuova password e codice MFA.");
            std::process::exit(2);
        }
    }
}
