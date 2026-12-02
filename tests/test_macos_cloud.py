import unittest
from unittest.mock import patch

from scripts.build_macos_pkg import mac_config, main


class MacCloudTests(unittest.TestCase):
    def test_mac_profile_removes_signing_keys_and_preserves_client_options(self):
        original = {'appname':'Brand', 'clientIdentity':'SpedDesk', 'exename':'SpedDesk',
                    'signWinPfxBase64':'private-key', 'signWinPassword':'secret',
                    'signMacP12':'local-cert', 'msiLanguage':'it-it',
                    'permanentPassword':'client-test-password', 'verificationMethod':'use-both-passwords',
                    'apiServer':'https://build.example.org:8443', 'iconbase64':'test-icon'}
        profile = mac_config(original)
        self.assertFalse(any(key.startswith('sign') for key in profile))
        self.assertEqual(profile['appname'], profile['clientIdentity'])
        self.assertEqual(profile['verificationMethod'],'use-both-passwords')
        self.assertEqual(profile['apiServer'], original['apiServer'])
        self.assertEqual(profile['iconbase64'],'test-icon')
        self.assertEqual(original['appname'],'Brand')

    def test_build_refuses_non_mac_without_running_tools(self):
        with patch('scripts.build_macos_pkg.platform.system', return_value='Windows'), \
             patch('scripts.build_macos_pkg.sys.argv',['build_macos_pkg.py']), \
             patch('scripts.build_macos_pkg.subprocess.run') as run:
            with self.assertRaisesRegex(RuntimeError,'macOS runner'):
                main()
            run.assert_not_called()
