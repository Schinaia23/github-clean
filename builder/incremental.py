"""Preserve timestamps of identical tracked inputs after reset/customization.

This does not decide cache validity: Cargo/CMake/Flutter still do that work.
Snapshots are in memory and contain hashes, never configuration contents.
"""
import hashlib
import os
import subprocess


def _fingerprint(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.digest()


def capture(root):
    try:
        result = subprocess.run(
            ["git", "ls-files", "--recurse-submodules", "-z"], cwd=root,
            capture_output=True, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return {}
    snapshot = {}
    root = os.path.realpath(root)
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        path = os.path.join(root, os.fsdecode(raw))
        try:
            if os.path.islink(path) or os.path.commonpath((root, os.path.realpath(path))) != root:
                continue
            info = os.stat(path)
            snapshot[path] = (info.st_size, info.st_mode, _fingerprint(path), info.st_mtime_ns)
        except (OSError, ValueError):
            continue
    return snapshot


def restore(snapshot):
    restored = 0
    for path, (size, mode, digest, mtime) in snapshot.items():
        try:
            if os.path.islink(path):
                continue
            info = os.stat(path)
            if info.st_mtime_ns == mtime:
                continue
            if info.st_size == size and info.st_mode == mode and _fingerprint(path) == digest:
                os.utime(path, ns=(info.st_atime_ns, mtime))
                restored += 1
        except OSError:
            continue  # Optional optimization: never prevent a normal rebuild.
    return restored
