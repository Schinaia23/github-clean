// Pure policy: an attended session requires a known, unlocked interactive user.
pub fn user_available(username: Option<&str>, locked: bool, logon_ui: Option<bool>) -> bool {
    let interactive = username.map_or(false, |name| {
        !name.trim().is_empty() && !name.eq_ignore_ascii_case("SYSTEM")
    });
    interactive && !locked && logon_ui == Some(false)
}

#[cfg(test)]
mod tests {
    use super::user_available;

    #[test]
    fn permits_known_unlocked_interactive_user() {
        assert!(user_available(Some("Mario"), false, Some(false)));
        assert!(user_available(Some("Utente è"), false, Some(false)));
    }

    #[test]
    fn rejects_missing_or_system_user() {
        for name in [None, Some(""), Some(" "), Some("SYSTEM"), Some("system")] {
            assert!(!user_available(name, false, Some(false)));
        }
    }

    #[test]
    fn rejects_lock_login_and_unknown_desktop_state() {
        assert!(!user_available(Some("Mario"), true, Some(false)));
        assert!(!user_available(Some("Mario"), false, Some(true)));
        assert!(!user_available(Some("Mario"), false, None));
    }
}
