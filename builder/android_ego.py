"""Isolated, attended Android host profile. No Windows policy is reused."""
import base64
import json
from pathlib import Path

from .config_gen import build_custom_env

APP_ID = 'com.spedicati.speddesk.ego'
IDENTITY = 'SpedDeskEGO'


def make_profile(base):
    # Explicit allowlist: never copy desktop signing material or credentials.
    if not all(base.get(key) for key in ('serverIP', 'key', 'apiServer')):
        raise ValueError('Server ID, public server key and API URL are required')
    return {
        **{key: base[key] for key in ('serverIP', 'key', 'apiServer')},
        'appname': 'SpedDesk EGO', 'exename': IDENTITY,
        'clientIdentity': IDENTITY, 'androidappid': APP_ID,
        'direction': 'incoming', 'settings': 'settingsY',
        'clientLanguage': 'it', 'clientLanguageMode': 'override',
        'enableKeyboard': True, 'permissionsType': 'custom',
        'passApproveMode': 'click',
        'verificationMethod': 'use-temporary-password',
        'verificationMethodMode': 'override',
        'overrideManual': '\n'.join([
            'approve-mode=click', 'enable-keyboard=Y',
            'enable-webrtc=Y', 'allow-websocket=Y',
            'allow-hide-cm=N', 'enable-trusted-devices=N',
            'enable-clipboard=N', 'enable-file-transfer=N',
            'enable-audio=N', 'enable-tunnel=N', 'enable-terminal=N',
            'enable-remote-restart=N', 'allow-remote-config-modification=N',
            'enable-camera=N', 'enable-remote-printer=N',
        ]),
    }


def payload(profile):
    env = build_custom_env(profile)
    data = json.loads(base64.b64decode(env['CUSTOM_B64']))
    fixed = data['override-settings']
    if (data.get('password') or data.get('conn-type') != 'incoming'
            or fixed.get('approve-mode') != 'click'
            or fixed.get('verification-method') != 'use-temporary-password'):
        raise ValueError('Android EGO must require local consent, without a permanent password')
    return env, data


def apply(source, profile):
    source = Path(source)
    env, data = payload(profile)
    changed = []

    def replace(relative, old, new, count=1):
        path = source / relative
        text = path.read_text(encoding='utf-8')
        if text.count(old) != count:
            raise ValueError(f'Unexpected pristine source: {relative}')
        path.write_text(text.replace(old, new), encoding='utf-8', newline='\n')
        changed.append(relative)

    replace('libs/hbb_common/src/config.rs', '"rs-ny.rustdesk.com"', json.dumps(profile['serverIP']))
    replace('libs/hbb_common/src/config.rs',
            '"OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw="', json.dumps(profile['key']))
    replace('src/common.rs', '"https://admin.rustdesk.com".to_owned()',
            json.dumps(profile['apiServer']) + '.to_owned()')
    # Same local config customization as DVForge; no transport/auth changes.
    signature_check = '''    const KEY: &str = "5Qbwsde3unUcJBtrx9ZkvUmwFNoExHzpryHuPUdqlWM=";
    let Some(pk) = get_rs_pk(KEY) else {
        log::error!("Failed to parse public key of custom client");
        return;
    };
    let Ok(data) = sign::verify(&data, &pk) else {
        log::error!("Failed to dec custom client config");
        return;
    };
'''
    replace('src/common.rs', signature_check, '')
    kt = 'flutter/android/app/src/main/kotlin/com/carriez/flutter_hbb/MainService.kt'
    replace(kt, 'FFI.startServer(configPath, homePath, "")',
            f'FFI.startServer(configPath, homePath, "{env["CUSTOM_B64"]}")')
    replace('flutter/lib/models/native_model.dart', "customClientConfig: '',",
            f"customClientConfig: '{env['CUSTOM_B64']}',")
    replace('flutter/android/app/build.gradle',
            'applicationId "com.carriez.flutter_hbb"', f'applicationId "{APP_ID}"')
    # Test APK only: use Android debug signing, without exporting desktop PFXs.
    replace('flutter/android/app/build.gradle',
            'signingConfig signingConfigs.release', 'signingConfig signingConfigs.debug')
    manifest = 'flutter/android/app/src/main/AndroidManifest.xml'
    replace(manifest, 'android:label="RustDesk"', 'android:label="SpedDesk EGO"')
    replace(manifest, 'android:label="RustDesk Input"', 'android:label="SpedDesk EGO Input"')
    replace(manifest, 'android:scheme="rustdesk"', 'android:scheme="speddeskego"')
    # This variant is started by the person receiving assistance, never at boot.
    replace(manifest, 'android:name=".BootReceiver"\n            android:enabled="true"',
            'android:name=".BootReceiver"\n            android:enabled="false"')
    replace(manifest, '    <uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />\n', '')
    assets = source / 'flutter/assets/custom_.txt'
    assets.write_text(env['CUSTOM_B64'], encoding='utf-8')
    replace('flutter/android/app/src/main/res/values/strings.xml',
            '<string name="app_name">RustDesk</string>', '<string name="app_name">SpedDesk EGO</string>')
    return {'application_id': APP_ID, 'identity': IDENTITY,
            'changed_files': sorted(set(changed + ['flutter/assets/custom_.txt'])),
            'policy': data, 'signing': 'debug-test-only', 'runtime_tested': False}
