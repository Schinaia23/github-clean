"""Build the isolated EGO source bundle on Linux, without installing the APK."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import traceback
import zipfile


def run(command, cwd=None):
    subprocess.run([str(item) for item in command], cwd=cwd, check=True)


def normalize_build_scripts(source):
    # Git archives produced on Windows may contain CRLF. Linux bash and git
    # apply need LF; ZIP extraction also does not preserve executable bits.
    for path in source.rglob('*'):
        if path.is_file() and (path.suffix in ('.sh', '.diff', '.patch') or path.name == 'gradlew'):
            content = path.read_bytes()
            if b'\r\n' in content:
                path.write_bytes(content.replace(b'\r\n', b'\n'))
            if path.suffix == '.sh' or path.name == 'gradlew':
                path.chmod(path.stat().st_mode | 0o111)


def ensure_host_openssl():
    result = subprocess.run(['pkg-config', '--exists', 'openssl'])
    if result.returncode:
        if not Path('/.dockerenv').exists() or os.geteuid() != 0:
            raise RuntimeError('Install libssl-dev in the Linux builder before compilation')
        print('Adding missing host OpenSSL headers inside the EGO build container.', flush=True)
        run(['apt-get', 'update'])
        run(['apt-get', 'install', '-y', '--no-install-recommends', 'libssl-dev'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--source', type=Path)
    args = parser.parse_args()
    work = (Path(__file__).resolve().parent if (Path(__file__).resolve().parent / 'src').is_dir()
            else Path(__file__).resolve().parents[1] / 'workspace/android-ego-build')
    source = (args.source or work / 'src').resolve()
    out = work / 'output'
    missing = []
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'AMD64'):
        missing.append('Linux x86_64 builder (same host used by upstream Android CI)')
    for tool in ('java', 'flutter', 'cargo', 'rustup', 'git', 'bash', 'ninja', 'cmake', 'clang', 'nasm', 'pkg-config'):
        if not shutil.which(tool):
            missing.append(tool)
    sdk = Path(os.environ.get('ANDROID_SDK_ROOT', '/nonexistent'))
    ndk = Path(os.environ.get('ANDROID_NDK_HOME', '/nonexistent'))
    vcpkg = Path(os.environ.get('VCPKG_ROOT', '/nonexistent'))
    if not (sdk / 'platforms/android-36/android.jar').is_file():
        missing.append('Android SDK platform 36 via ANDROID_SDK_ROOT')
    if not (ndk / 'toolchains/llvm/prebuilt/linux-x86_64/bin/clang').is_file():
        missing.append('Android NDK r28c via ANDROID_NDK_HOME')
    if not (vcpkg / 'vcpkg').is_file():
        missing.append('Dedicated vcpkg checkout via VCPKG_ROOT')
    signers = sorted((sdk / 'build-tools').glob('*/apksigner'))
    if not signers:
        missing.append('Android SDK build-tools/apksigner')
    report = {'source_prepared': (source / 'Cargo.toml').is_file(),
              'missing': missing, 'build_completed': False, 'device_tested': False}
    work.mkdir(parents=True, exist_ok=True)
    (work / 'preflight.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if missing:
        print('Build unavailable: ' + '; '.join(missing))
        return 2
    if not report['source_prepared']:
        raise RuntimeError('Prepare the EGO sources first')
    if args.preflight:
        print('Required build tools found; version checks run before compilation')
        return 0
    if out.exists():
        raise RuntimeError('Existing EGO output must be preserved; refusing overwrite')
    normalize_build_scripts(source)
    ensure_host_openssl()
    # Pinned to the versions from the source release's Android CI.
    os.environ['RUSTUP_TOOLCHAIN'] = '1.75.0'
    os.environ['RUSTC_WRAPPER'] = ''
    os.environ['CARGO_TARGET_DIR'] = str(source / 'target')
    os.environ['CARGO_TARGET_AARCH64_LINUX_ANDROID_RUSTFLAGS'] = '-C link-arg=-Wl,-z,max-page-size=16384'
    java = subprocess.check_output(['java', '-version'], stderr=subprocess.STDOUT).decode()
    flutter = json.loads(subprocess.check_output(['flutter', '--version', '--machine']))
    if '"17.' not in java or flutter['frameworkVersion'] != '3.24.5':
        raise RuntimeError('Requires JDK 17 and Flutter 3.24.5')
    vcpkg_commit = subprocess.check_output(['git', '-C', str(vcpkg), 'rev-parse', 'HEAD']).decode().strip()
    if vcpkg_commit != '9e593bb18ea69cc5095e012465dcd675a822ed0d':
        raise RuntimeError('Unexpected vcpkg revision; use a dedicated pinned checkout')
    flutter_root = Path(shutil.which('flutter')).resolve().parents[1]
    patch = source / '.github/patches/flutter_3.24.4_dropdown_menu_enableFilter.diff'
    reverse = subprocess.run(['git', '-C', str(flutter_root), 'apply', '--reverse', '--check', str(patch)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if reverse.returncode:
        run(['git', '-C', flutter_root, 'apply', '--check', patch])
        run(['git', '-C', flutter_root, 'apply', patch])
    run(['rustup', 'target', 'add', 'aarch64-linux-android'])
    run(['cargo', 'install', 'cargo-ndk', '--version', '3.1.2', '--locked'])
    run(['bash', 'flutter/build_android_deps.sh', 'arm64-v8a'], source)
    # Only the library is needed on Android, never host binaries.
    run(['cargo', 'ndk', '--platform', '21', '--target', 'aarch64-linux-android',
         'build', '--locked', '--release', '--lib', '--features', 'flutter,hwcodec'], source)
    native = source / 'target/aarch64-linux-android/release/liblibrustdesk.so'
    header = native.read_bytes()[:20]
    if header[:6] != b'\x7fELF\x02\x01' or int.from_bytes(header[18:20], 'little') != 183:
        raise RuntimeError('Expected ARM64 ELF library')
    jni = source / 'flutter/android/app/src/main/jniLibs/arm64-v8a'
    jni.mkdir(parents=True, exist_ok=True)
    shutil.copy2(native, jni / 'librustdesk.so')
    shutil.copy2(ndk / 'toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so', jni)
    run(['flutter', 'pub', 'get'], source / 'flutter')
    run(['flutter', 'build', 'apk', '--release', '--target-platform', 'android-arm64',
         '--split-per-abi', '--build-number', '101'], source / 'flutter')
    apk = source / 'flutter/build/app/outputs/flutter-apk/app-arm64-v8a-release.apk'
    with zipfile.ZipFile(apk) as archive:
        for relative in ('lib/arm64-v8a/librustdesk.so', 'assets/flutter_assets/assets/custom_.txt'):
            if relative not in archive.namelist():
                raise RuntimeError('Missing APK content: ' + relative)
        expected = (source / 'flutter/assets/custom_.txt').read_bytes()
        if archive.read('assets/flutter_assets/assets/custom_.txt') != expected:
            raise RuntimeError('Unexpected embedded config')
    verification = subprocess.check_output([str(signers[-1]), 'verify', '--verbose', '--print-certs', str(apk)]).decode()
    out.mkdir()
    target = out / 'SpedDeskEGO-1.5.1-rev1-arm64-TEST.apk'
    shutil.copy2(apk, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (out / 'SHA256SUMS.txt').write_text(f'{digest}  {target.name}\n')
    (out / 'signature.txt').write_text(verification)
    report.update(build_completed=True, missing=[], apk=target.name, sha256=digest,
                  signing='debug-test-only', desktop_tested=False, browser_tested=False)
    (out / 'VERIFICA.json').write_text(json.dumps(report, indent=2))
    print('APK built and signature verified. Device/desktop/browser acceptance remains open.')
    return 0


if __name__ == '__main__':
    runner = Path(__file__).resolve()
    initial_stamp = runner.stat().st_mtime_ns
    retry_request = runner.parent / 'retry-build.txt'
    initial_request = retry_request.read_bytes() if retry_request.exists() else b''
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        # The authorized container can keep its caches and wait for a scoped
        # source/runner repair without requiring another host-side Docker call.
        if not Path('/.dockerenv').exists() or '--preflight' in sys.argv:
            sys.exit(1)
        status = runner.parent / 'build-waiting.json'
        status.write_text(json.dumps({'state': 'waiting-for-build-repair', 'apk_built': False}))
        print('Build stopped. Waiting up to 30 minutes for a runner update or retry-build.txt change. Ctrl+C stops the container.', flush=True)
        deadline = time.monotonic() + 1800
        while time.monotonic() < deadline:
            request = retry_request.read_bytes() if retry_request.exists() else b''
            if runner.stat().st_mtime_ns != initial_stamp or request != initial_request:
                status.write_text(json.dumps({'state': 'retrying-build', 'apk_built': False}))
                print('Build repair detected; resuming with existing caches.', flush=True)
                os.execv(sys.executable, [sys.executable, str(runner), *sys.argv[1:]])
            time.sleep(2)
        print('No repair received within 30 minutes; container stopping.', flush=True)
        sys.exit(1)
