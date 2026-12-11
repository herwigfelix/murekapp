# chrome_install.py — Chrome for Testing besorgen (wie klango4/net/webengine.py).
#
# Der VOLLE Chrome for Testing (nicht chrome-headless-shell, nicht Playwright-
# Chromium) wird beim ersten Gebrauch nach ~/.murekapp/browser/<version>
# geladen. "current" enthält die aktive Version.

from __future__ import annotations

import os
import platform as _platform
import shutil
import sys
import zipfile
from pathlib import Path

import requests

from .i18n import _

CFT_JSON = ("https://googlechromelabs.github.io/chrome-for-testing/"
            "last-known-good-versions-with-downloads.json")


def base_dir() -> Path:
    d = Path.home() / ".murekapp" / "browser"
    d.mkdir(parents=True, exist_ok=True)
    return d


def platform_id() -> str | None:
    arm = _platform.machine().lower() in ("arm64", "aarch64")
    if sys.platform == "darwin":
        return "mac-arm64" if arm else "mac-x64"
    if sys.platform == "win32":
        return "win64" if sys.maxsize > 2 ** 32 else "win32"
    if sys.platform.startswith("linux"):
        return "linux64"
    return None


def current_version() -> str | None:
    try:
        return (base_dir() / "current").read_text().strip() or None
    except OSError:
        return None


def exe_for(version: str) -> Path | None:
    plat = platform_id()
    if not plat:
        return None
    d = base_dir() / version / ("chrome-" + plat)
    if sys.platform == "darwin":
        p = (d / "Google Chrome for Testing.app" / "Contents" / "MacOS" /
             "Google Chrome for Testing")
    elif sys.platform == "win32":
        p = d / "chrome.exe"
    else:
        p = d / "chrome"
    return p if p.is_file() else None


def installed_exe() -> Path | None:
    env = os.environ.get("MUREKAPP_CHROME")
    if env and Path(env).is_file():
        return Path(env)
    v = current_version()
    return exe_for(v) if v else None


def install(progress=None) -> str:
    """Neueste stabile Version laden. progress(got, total) optional."""
    plat = platform_id()
    if not plat:
        raise RuntimeError(_("Diese Plattform wird nicht unterstützt"))
    base = base_dir()
    j = requests.get(CFT_JSON, timeout=(20, 60)).json()
    stable = j["channels"]["Stable"]
    version = stable["version"]
    if current_version() == version and exe_for(version):
        return version
    url = next(d["url"] for d in stable["downloads"]["chrome"]
               if d.get("platform") == plat)
    zpath = base / (version + ".zip.part")
    with requests.get(url, stream=True, timeout=(20, 120)) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("content-length") or 0)
        got = 0
        with open(zpath, "wb") as f:
            for chunk in resp.iter_content(256 * 1024):
                f.write(chunk)
                got += len(chunk)
                if progress:
                    progress(got, total)
    tmp = base / (version + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            name = info.filename
            if name.startswith("/") or ".." in Path(name).parts:
                continue
            out = tmp / name
            if info.is_dir():
                out.mkdir(parents=True, exist_ok=True)
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            mode = (info.external_attr >> 16) & 0o177777
            if mode & 0o170000 == 0o120000:          # Symlink (macOS .app)
                os.symlink(z.read(info).decode("utf-8"), out)
                continue
            with z.open(info) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst)
            if mode & 0o777:
                os.chmod(out, mode & 0o777)
    zpath.unlink()
    dest = base / version
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)
    if exe_for(version) is None:
        raise RuntimeError(_("Das Paket enthält keinen Browser"))
    (base / "current").write_text(version)
    for d in base.iterdir():
        if d.name[:1].isdigit() and d.name != version and d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
    return version


if __name__ == "__main__":
    v = install(lambda g, t: print("\r%d/%d MB" % (g >> 20, t >> 20),
                                   end="", flush=True))
    print("\nInstalliert:", v, installed_exe())
