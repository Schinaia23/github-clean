// Pure decision rules, also compiled separately for regression tests.
pub fn ready(password_valid: bool, password_provisioned: bool, mfa_valid: bool, enrollment_matches: bool) -> bool {
    password_valid && password_provisioned && mfa_valid && enrollment_matches
}

pub fn password_allowed(length: usize, same_as_previous: bool) -> bool {
    length >= 20 && !same_as_previous
}

pub fn authenticated(permanent_password: bool, fresh_totp: bool) -> bool {
    permanent_password && fresh_totp
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn incomplete_enrollment_is_always_denied() {
        for bits in 0..15 {
            assert!(!ready(bits & 1 != 0, bits & 2 != 0, bits & 4 != 0, bits & 8 != 0));
        }
        assert!(ready(true, true, true, true));
    }
    #[test]
    fn rejects_short_and_reused_passwords() {
        assert!(!password_allowed(19, false));
        assert!(!password_allowed(32, true));
        assert!(password_allowed(24, false));
    }
    #[test]
    fn each_connection_requires_both_factors() {
        assert!(!authenticated(false, false));
        assert!(!authenticated(true, false));
        assert!(!authenticated(false, true));
        assert!(authenticated(true, true));
    }
}
