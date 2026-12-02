import base64
import json
import unittest

from builder.android_ego import APP_ID, make_profile, payload


class AndroidEgoPolicyTests(unittest.TestCase):
    def test_desktop_secrets_and_windows_only_policy_are_not_inherited(self):
        base = {'serverIP': 'test.invalid:21116', 'key': 'public-test-key',
                'apiServer': 'https://test.invalid', 'permanentPassword': 'DO-NOT-COPY',
                'signPfxBase64': 'DO-NOT-COPY', 'attendedOnly': True,
                'overrideManual': 'approve-mode=password\nlang=en'}
        profile = make_profile(base)
        env, data = payload(profile)
        self.assertNotIn('DO-NOT-COPY', json.dumps(profile))
        self.assertNotIn('speddesk-attended-only', json.dumps(data))
        self.assertEqual(env['CUSTOM_ANDROID_APP_ID'], APP_ID)
        self.assertEqual(data['override-settings']['approve-mode'], 'click')
        self.assertEqual(data['override-settings']['lang'], 'it')
        self.assertEqual(data['override-settings']['enable-file-transfer'], 'N')
        self.assertEqual(json.loads(base64.b64decode(env['CUSTOM_B64'])), data)

    def test_refuses_permanent_password_or_password_only_approval(self):
        profile = make_profile({'serverIP': 'test.invalid', 'key': 'public',
                                'apiServer': 'https://test.invalid'})
        profile['permanentPassword'] = 'unwanted'
        with self.assertRaises(ValueError):
            payload(profile)
        del profile['permanentPassword']
        profile['overrideManual'] = 'approve-mode=password'
        with self.assertRaises(ValueError):
            payload(profile)


if __name__ == '__main__':
    unittest.main()
