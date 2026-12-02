"""Build a macOS client on a Mac runner, then create a genuine component PKG.

Configuration is supplied through an Actions secret, never committed here.
No Apple signing identity or notarization credentials are used by this workflow.
"""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from builder import config_gen, orchestrator, toolchains


def mac_config(config):
    config = {key: value for key, value in config.items()
              if not key.startswith('sign') and key not in ('portableAssets', 'msiLanguage')}
    # Use one stable bundle/runtime identity, independent of Windows branding.
    display = config.get('appname') or 'RustDesk'
    identity = config.get('clientIdentity') or display
    config['appname'] = identity
    config['clientIdentity'] = identity
    if not config.get('slogan') and display != identity:
        config['slogan'] = 'Powered by ' + display
    return config


def main():
    config_path = ROOT / 'configs/RustDesk.json'
    if '--export-profile' in sys.argv:
        config = mac_config(config_gen.load_config(str(config_path)))
        config_gen.pack_portable(config, str(ROOT))
        destination = ROOT/'workspace/macos-private-profile.json'
        destination.write_text(json.dumps(config, indent=2), encoding='utf-8')
        print('Private macOS profile:', destination)
        return
    if '--prepare' in sys.argv:
        raw = os.environ.get('DVFORGE_CONFIG_JSON')
        if not raw:
            raise RuntimeError('Set the private Actions secret DVFORGE_MACOS_CONFIG_JSON first')
        config = mac_config(json.loads(raw))
        config_gen.save_config(str(config_path), config, root=str(ROOT))
        print('macOS configuration prepared; values are not printed.')
        return
    if platform.system() != 'Darwin':
        raise RuntimeError('Compilation and pkgbuild require a macOS runner')
    arch = os.environ.get('DVFORGE_MAC_ARCH', 'apple-silicon')
    targets = {'apple-silicon': 'macos-arm64-dmg', 'intel': 'macos-x86_64-dmg'}
    if arch not in targets:
        raise ValueError('Unknown macOS architecture')
    toolchains.apply_persisted_env(str(ROOT))
    config = config_gen.load_config(str(config_path))
    build = orchestrator.Build('1.4.9', [targets[arch]], config, str(ROOT/'workspace'))
    result = build.execute()
    if not result.get('ok'):
        raise RuntimeError('macOS build failed; inspect the build log')
    product = build._macos_product_name()
    app = Path(build.src_dir)/'flutter/build/macos/Build/Products/Release'/f'{product}.app'
    if not build._macos_app_complete(str(app)):
        raise RuntimeError('Incomplete application bundle: refusing to generate PKG')
    output = ROOT/'workspace/output/macos/1.4.9'/arch
    output.mkdir(parents=True, exist_ok=True)
    package = output/f'{build._output_basename()}-1.4.9-{arch}.pkg'
    bundle_id = 'com.speddesk.client' if product == 'SpedDesk' else 'com.dvforge.' + product.lower()
    subprocess.run(['pkgbuild', '--component', str(app), '--install-location', '/Applications',
                    '--identifier', bundle_id, '--version', '1.4.9', str(package)], check=True)
    subprocess.run(['pkgutil', '--payload-files', str(package)], check=True)
    print('Created PKG:', package)


if __name__ == '__main__':
    main()
