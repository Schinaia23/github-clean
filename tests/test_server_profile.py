import json
from pathlib import Path
import shutil
import tempfile
import unittest
from builder import config_gen, server_profile


class ServerProfileTests(unittest.TestCase):
    def test_rejects_embedded_secret_or_attended_policy(self):
        for conflicting in ({"permanentPassword": "test-only"}, {"attendedOnly": True}):
            with self.assertRaises(ValueError):
                config_gen.build_custom_env(dict(conflicting, serverHardened=True))

    def test_locks_permissions_and_authentication_above_manual_options(self):
        p = json.loads(config_gen.build_custom_env({"serverHardened": True,
            "settings":"settingsY", "overrideManual":"enable-terminal=Y\napprove-mode=click"})["CUSTOM_TXT"])
        self.assertNotIn("password", p)
        self.assertNotIn("disable-settings", p)
        fixed = p["override-settings"]
        for key, value in {"speddesk-server-hardened":"Y", "approve-mode":"password",
                           "verification-method":"use-permanent-password", "enable-terminal":"N",
                           "enable-file-transfer":"N", "enable-tunnel":"N", "enable-trusted-devices":"N"}.items():
            self.assertEqual(fixed[key], value)

    def test_does_not_change_existing_client_profiles(self):
        env = config_gen.build_custom_env({"attendedOnly": True})
        self.assertEqual(env["CUSTOM_SERVER_HARDENED"], "false")
        self.assertEqual(json.loads(env["CUSTOM_TXT"])["override-settings"]["approve-mode"], "click")

    def test_native_patch_validates_and_reapplies_to_current_checkout(self):
        checkout = Path(__file__).resolve().parents[1] / "workspace/rustdesk-src"
        relatives = ("src/lib.rs", "src/server/connection.rs", "src/ipc.rs", "src/core_main.rs")
        if not all((checkout / name).exists() for name in relatives):
            self.skipTest("Local RustDesk checkout unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in relatives:
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(checkout / name, p)
            server_profile.apply(root, lambda _: None)
            before = {name:(root/name).read_bytes() for name in relatives}
            server_profile.apply(root, lambda _: None)
            self.assertEqual(before, {name:(root/name).read_bytes() for name in relatives})
            self.assertIn(b"Server enrollment requires", before["src/server/connection.rs"])
            self.assertIn(b"server_mfa ||", before["src/server/connection.rs"])
            self.assertIn(b"authentication_complete(", before["src/server/connection.rs"])
            self.assertIn(b"OTP is accepted only after", before["src/server/connection.rs"])
