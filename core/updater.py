"""Network and installer operations; no Tk calls in worker threads."""
import os
import hashlib
import re
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import requests

REPO = "https://github.com/kostenkodm/countdown_timer"
API_URL = "https://api.github.com/repos/kostenkodm/countdown_timer/releases/latest"


@dataclass(frozen=True)
class Release:
    version: str
    installer: str
    manifest: str
    portable: str = ""


def latest_release():
    response = requests.get(API_URL, timeout=(5, 10), headers={"Accept": "application/vnd.github+json", "Cache-Control": "no-cache"})
    response.raise_for_status()
    data = response.json()
    tag = data["tag_name"]
    version = tag.removeprefix("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid release version")
    if data.get("draft") or data.get("prerelease"):
        raise ValueError("Release is not stable")
    assets = {asset["name"]: asset["browser_download_url"] for asset in data["assets"]}
    base = REPO + "/releases/download/" + tag + "/"
    def asset(name, required=True):
        url = assets.get(name, "")
        if not url and not required:
            return ""
        if url != base + name:
            raise ValueError("Missing or invalid release asset: " + name)
        return url
    return Release(version, asset("TransparentTimerSetup.exe"), asset("sha256sum.txt", False),
                   asset("timer_portable.zip", False))


def remote_version():
    return latest_release().version


def is_newer(remote, local):
    a, b = [int(x) for x in remote.split(".")], [int(x) for x in local.split(".")]
    n = max(len(a), len(b))
    return a + [0] * (n - len(a)) > b + [0] * (n - len(b))


def download_installer(report, cancelled, release=None):
    release = release or latest_release()
    folder = Path(tempfile.mkdtemp(prefix="TransparentTimer-update-"))
    target = folder / "TransparentTimerSetup.exe"
    try:
        headers = {"Cache-Control": "no-cache, no-store", "Accept-Encoding": "identity"}
        with requests.get(release.installer,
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
        verified = False
        if release.manifest:
            manifest = requests.get(release.manifest, timeout=(5, 10), headers={"Cache-Control": "no-cache"})
            manifest.raise_for_status()
            lines = [line.split() for line in manifest.text.splitlines()]
            entries = [parts[0].lower() for parts in lines if len(parts) == 2 and parts[1].lstrip("*") == target.name]
            if len(entries) != 1:
                raise ValueError("Missing or ambiguous installer checksum")
            expected = entries[0]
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
