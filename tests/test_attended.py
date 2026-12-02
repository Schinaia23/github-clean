import json
from pathlib import Path
import tempfile
import unittest

from builder import attended, config_gen


class AttendedTests(unittest.TestCase):
    def test_old_profile_does_not_enable_presence_guard(self):
        env = config_gen.build_custom_env({"permanentPassword": "test-only"})
        self.assertEqual(env["CUSTOM_ATTENDED_ONLY"], "false")
        self.assertNotIn("speddesk-attended-only", json.loads(env["CUSTOM_TXT"])["override-settings"])

    def test_attended_policy_overrides_old_unattended_options(self):
        payload = json.loads(config_gen.build_custom_env({
            "attendedOnly": True, "hidecm": "on",
            "verificationMethod": "use-both-passwords", "verificationMethodMode": "override",
            "overrideManual": "approve-mode=password\nhide-tray=Y\nallow-logon-screen-password=Y\nenable-file-transfer=N",
        })["CUSTOM_TXT"])
        self.assertNotIn("password", payload)
        fixed = payload["override-settings"]
        for key, value in {"approve-mode": "click", "verification-method": "use-temporary-password",
                           "hide-tray": "N", "allow-logon-screen-password": "N",
                           "enable-file-transfer": "Y", "allow-hide-cm": "N"}.items():
            self.assertEqual(fixed[key], value)

    def test_rejects_password_in_attended_profile(self):
        with self.assertRaisesRegex(ValueError, "permanent password"):
            config_gen.build_custom_env({"attendedOnly": True, "permanentPassword": "test-only"})

    def test_patch_is_repeatable_and_requires_all_guard_sites(self):
        fixture = """    async fn on_open(&mut self, addr: SocketAddr) -> bool {
    async fn send_logon_response_and_keep_alive(&mut self) -> bool {
                _ = second_timer.tick() => {
            log::info!("Running port forwarding loop");
                    res = forward.next() => {
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            connection = root / "src/server/connection.rs"
            windows = root / "src/platform/windows.rs"
            connection.parent.mkdir(parents=True)
            windows.parent.mkdir(parents=True)
            connection.write_text(fixture)
            windows.write_text("fn get_current_session_username() -> Option<String> {")
            attended.apply(root, lambda _: None)
            patched = connection.read_bytes()
            attended.apply(root, lambda _: None)
            self.assertEqual(connection.read_bytes(), patched)
            connection.write_text(fixture.replace("_ = second_timer.tick() => {", "changed"))
            before = connection.read_bytes()
            with self.assertRaisesRegex(RuntimeError, "safely patch"):
                attended.apply(root, lambda _: None)
            self.assertEqual(connection.read_bytes(), before)
