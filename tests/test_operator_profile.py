import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from builder import config_gen, operator_profile


ROOT=Path(__file__).resolve().parents[1]


class OperatorProfileTests(unittest.TestCase):
    def test_profile_allowlist_discards_credentials_and_host_restrictions(self):
        base={"serverIP":"server.test", "key":"public-key", "permanentPassword":"test-secret",
              "signWinPfxBase64":"test-private", "csrfmiddlewaretoken":"test-session",
              "defaultManual":"access_token=test-token", "attendedOnly":True}
        profile=operator_profile.make_profile(base)
        text=json.dumps(profile)
        for secret in ('test-secret','test-private','test-session','test-token'):
            self.assertNotIn(secret,text)
        self.assertEqual(profile['key'],'public-key')
        self.assertEqual(profile['direction'],'outgoing')
        self.assertEqual(profile['apiServer'],'https://assistenza.spedicati.com')

    def test_operator_payload_has_mutable_preferences_and_fixed_direction(self):
        profile=operator_profile.make_profile({})
        profile['direction']='incoming'
        payload=json.loads(config_gen.build_custom_env(profile)['CUSTOM_TXT'])
        self.assertEqual(payload['conn-type'],'outgoing')
        self.assertEqual(payload['app-name'],operator_profile.IDENTITY)
        self.assertNotIn('password',payload)
        self.assertNotIn('disable-account',payload)
        self.assertNotIn('disable-settings',payload)
        for key,value in {'view-only':'N','disable-clipboard':'N','enable-file-copy-paste':'Y',
                          'one-way-file-transfer':'N','enable-keyboard':'Y','enable-file-transfer':'Y'}.items():
            self.assertEqual(payload['default-settings'][key],value)
            self.assertNotIn(key,payload['override-settings'])

    def test_rejects_password_or_host_policy_and_shared_identity(self):
        for values in ({'permanentPassword':'test-only'}, {'attendedOnly':True},
                       {'serverHardened':True}, {'clientIdentity':'SpedDesk'}, {'exename':'SpedDesk'}):
            with self.assertRaises(ValueError):
                config_gen.build_custom_env(dict(operator_profile.make_profile({}),**values))

    def test_native_patch_is_idempotent_and_closes_engine_paths(self):
        originals=('libs/hbb_common/src/config.rs','src/common.rs','src/flutter_ffi.rs',
            'src/server/connection.rs','src/platform/windows.rs','src/privacy_mode/win_topmost_window.rs',
            'libs/portable/src/main.rs','src/core_main.rs','src/rendezvous_mediator.rs','src/hbbs_http/sync.rs',
            'flutter/windows/CMakeLists.txt','flutter/windows/runner/Runner.rc',
            'flutter/windows/runner/main.cpp','Cargo.toml','libs/portable/Cargo.toml')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for relative in originals:
                dst=root/relative;dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(ROOT/'workspace/rustdesk-src'/relative,dst)
            operator_profile.apply(root,lambda _:None)
            first={r:(root/r).read_bytes() for r in originals}
            operator_profile.apply(root,lambda _:None)
            self.assertEqual(first,{r:(root/r).read_bytes() for r in originals})
            connection=(root/'src/server/connection.rs').read_text()
            self.assertEqual(connection.count('SpedDesk operator: reject incoming sessions'),2)
            config=(root/'libs/hbb_common/src/config.rs').read_text()
            self.assertRegex(config,r'pub fn is_outgoing_only\(\) -> bool \{\s+true')
            windows=(root/'src/platform/windows.rs').read_text()
            self.assertNotIn('netsh advfirewall firewall add rule',windows)
            self.assertNotIn('RuntimeBroker_rustdesk.exe',windows)
            mediator=(root/'src/rendezvous_mediator.rs').read_text()
            start=mediator.index('pub async fn start_all()')
            body=mediator[start:mediator.index('let server = new_server();',start)]
            self.assertLess(body.index('hbbs_http::sync::start();'),body.index('if config::is_outgoing_only()'))
            self.assertIn('loop {\n                sleep(1.).await;',body)
            sync=(root/'src/hbbs_http/sync.rs').read_text()
            self.assertRegex(sync,r'if config::option2bool\("stop-service"[^\n]*\n\s*&& !config::is_outgoing_only\(\)')

    def test_msi_components_stable_unique_and_disjoint_from_client(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/'msi'
            shutil.copytree(ROOT/'workspace/rustdesk-src/res/msi/Package',target/'Package',
                            ignore=shutil.ignore_patterns('bin','obj'))
            operator_profile.prepare_msi(target)
            first={str(p.relative_to(target)):p.read_bytes() for p in target.rglob('*.wxs')}
            operator_profile.prepare_msi(target)
            self.assertEqual(first,{str(p.relative_to(target)):p.read_bytes() for p in target.rglob('*.wxs')})
            all_guids=[]
            for p in target.rglob('*.wxs'):
                all_guids+=re.findall(r'<Component\b[^>]*Guid="([^"]+)"',p.read_text())
            self.assertEqual(len(set(all_guids)),len(all_guids))
            self.assertNotEqual(operator_profile.UPGRADE_CODE,'79e95310-49f7-5b33-9f36-83f8070145ce')
            source=(target/'Package/Components/RustDesk.wxs').read_text()
            for action in ('CreateStartService','InstallPrinter','UninstallPrinter','TerminateBrokers','RemoveAmyuniIdd'):
                self.assertNotRegex(source,r'<Custom\s+Action="'+action+r'"')
