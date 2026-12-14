"""Network and installer operations; no Tk calls in worker threads."""
import os
import hashlib
import re
import shutil
import tempfile
import time
from pathlib import Path

import requests

REPO = "https://github.com/kostenkodm/countdown_timer"
VERSION_URL = REPO + "/raw/main/version.json"
INSTALLER_URL = REPO + "/releases/latest/download/TransparentTimerSetup.exe"
HASH_URL = REPO + "/releases/latest/download/sha256sum.txt"


def remote_version():
    response = requests.get(VERSION_URL, timeout=(5, 10), headers={"Cache-Control": "no-cache"})
    response.raise_for_status()
    version = response.json()["version"]
    if not isinstance(version, str) or not re.fullmatch(r"\d+(?:\.\d+)*", version):
        raise ValueError("Invalid version.json")
    return version


def is_newer(remote, local):
    a, b = [int(x) for x in remote.split(".")], [int(x) for x in local.split(".")]
    n = max(len(a), len(b))
    return a + [0] * (n - len(a)) > b + [0] * (n - len(b))


def download_installer(report, cancelled):
    folder = Path(tempfile.mkdtemp(prefix="TransparentTimer-update-"))
    target = folder / "TransparentTimerSetup.exe"
    try:
        headers = {"Cache-Control": "no-cache, no-store", "Accept-Encoding": "identity"}
        with requests.get(INSTALLER_URL, params={"_": int(time.time())},
                          headers=headers, stream=True, timeout=(10, 30)) as response:
            response.raise_for_status()
            total = int(response.headers.get("Content-Length") or 0)
            size = 0
            last = 0.0
            with target.open("wb") as file:
                for block in response.iter_content(65536):
                    if cancelled.is_set():
                        raise InterruptedError("Download cancelled")
                    if not block:
                        continue
                    file.write(block)
                    size += len(block)
                    if time.monotonic() - last >= 0.1:
                        report(size, total)
                        last = time.monotonic()
        if cancelled.is_set():
            raise InterruptedError("Download cancelled")
        if total and size != total:
            raise ValueError("Incomplete download")
        with target.open("rb") as file:
            if file.read(2) != b"MZ":
                raise ValueError("Downloaded file is not a Windows executable")
        manifest = requests.get(HASH_URL, timeout=(5, 10), headers={"Cache-Control": "no-cache"})
        verified = False
        if manifest.status_code != 404:
            manifest.raise_for_status()
            expected = manifest.text.strip().split()[0].lower()
            if not re.fullmatch(r"[0-9a-f]{64}", expected):
                raise ValueError("Invalid SHA-256 manifest")
            with target.open("rb") as file:
                actual = hashlib.file_digest(file, "sha256").hexdigest()
            if actual != expected:
                raise ValueError("Installer SHA-256 mismatch")
            verified = True
        if cancelled.is_set():
            raise InterruptedError("Download cancelled")
        return target, verified
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def launch_installer(path):
    os.startfile(str(path))
