import json
import tempfile
import unittest
from unittest.mock import Mock, patch
from builder import config_gen, detect, orchestrator


class ClientIdentityTests(unittest.TestCase):
    def test_brand_and_install_identity_can_differ(self):
        env = config_gen.build_custom_env({'appname':'Brand', 'exename':'Client', 'clientIdentity':'Client'})
        self.assertEqual(env['CUSTOM_APPNAME'], 'Brand')
        self.assertEqual(json.loads(env['CUSTOM_TXT'])['app-name'], 'Client')

    def test_both_passwords_override_legacy_hidecm_and_manual_settings(self):
        env = config_gen.build_custom_env({'hidecm':'on', 'verificationMethod':'use-both-passwords',
            'verificationMethodMode':'override', 'overrideManual':'verification-method=use-permanent-password',
            'permanentPassword':'test-only'})
        payload = json.loads(env['CUSTOM_TXT'])
        for section in ('default-settings','override-settings'):
            self.assertEqual(payload[section]['verification-method'],'use-both-passwords')
        self.assertEqual(payload['password'],'test-only')

    def test_msi_refuses_inconsistent_install_identity(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(detect,'host_info',return_value={'os':'Windows','arch':'x86_64'}):
            build = orchestrator.Build('1.4.9',['windows-x86_64-msi'],{'appname':'Brand','exename':'Client'},directory,Mock())
            with self.assertRaisesRegex(RuntimeError,'identity mismatch'):
                build._build_windows_msi()
