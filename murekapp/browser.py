# browser.py — der Chrome for Testing hinter murekapp.
#
# Normalbetrieb: kopflos (--headless=new). Zum Anmelden startet murekapp ihn
# einmal sichtbar, der Nutzer meldet sich bei Mureka an, danach wird Chrome
# sauber über Browser.close beendet (nur so landen die frischen Cookies im
# Profil — Chrome schreibt sie sonst erst nach ~30 s) und kopflos neu gestartet.
#
# Profil (Cookies, Anmeldung): ~/.murekapp/browser/profile.
# Gesteuert wird ein einziger Tab auf www.mureka.ai; alle API-Aufrufe laufen
# als fetch() IN diesem Tab — mit den Cookies und Kopfzeilen der echten Seite.

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import websocket

from . import chrome_install
from .cdp import CDPError, Connection

START_URL = "https://www.mureka.ai/create"

# Merkt sich die X-…-Kopfzeilen, die Murekas eigener Code (axios) setzt, damit
# unsere Aufrufe dieselben mitschicken.
HEADER_HOOK = r"""(function(){
if (window.__mkHook) return; window.__mkHook = 1; window.__mkHeaders = {};
var o = XMLHttpRequest.prototype.setRequestHeader;
XMLHttpRequest.prototype.setRequestHeader = function(k, v) {
  try { if (/^x-/i.test(k) && !/timestamp/i.test(k)) window.__mkHeaders[k] = v; } catch (e) {}
  return o.apply(this, arguments);
};
})();"""


class BrowserError(Exception):
    pass


def _ua(major: str) -> str:
    if sys.platform == "win32":
        return ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/"
                "537.36 (KHTML, like Gecko) Chrome/%s.0.0.0 Safari/537.36"
                % major)
    return ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/"
            "537.36 (KHTML, like Gecko) Chrome/%s.0.0.0 Safari/537.36" % major)


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid,
                                  "/NH", "/FO", "CSV"], capture_output=True,
                                 creationflags=0x08000000).stdout
            return ('"%d"' % pid).encode() in out
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _lock_pid(profile: Path) -> int:
    """PID des Chrome, der das Profil hält (SingletonLock -> "host-pid")."""
    try:
        return int(os.readlink(profile / "SingletonLock").rsplit("-", 1)[1])
    except (OSError, ValueError, IndexError):
        return 0


def _win_locked(profile: Path) -> bool:
    """Windows: Chrome hält <profil>/lockfile offen, solange er läuft –
    löschen lässt sie sich dann nicht."""
    lock = profile / "lockfile"
    if not lock.exists():
        return False
    try:
        lock.unlink()
        return False
    except OSError:
        return True


def close_running(profile: Path) -> None:
    """Einen noch laufenden Chrome auf diesem Profil über seine DevTools-
    Verbindung beenden (Browser.close speichert die Cookies vorher) und
    warten, bis er wirklich weg ist."""
    pid = _lock_pid(profile)
    win = sys.platform == "win32"
    # Windows kennt den SingletonLock-Symlink nicht; dort zeigt die
    # gesperrte Datei "lockfile", dass noch ein Chrome das Profil hält.
    if win and not pid:
        if not _win_locked(profile):
            return
    elif not pid or not _pid_alive(pid):
        return
    try:
        lines = (profile / "DevToolsActivePort").read_text().splitlines()
        port, path = int(lines[0]), lines[1].strip()
        ws = websocket.create_connection("ws://127.0.0.1:%d%s" % (port, path),
                                         timeout=3, suppress_origin=True)
        try:
            ws.send(json.dumps({"id": 1, "method": "Browser.close"}))
            ws.recv()
        finally:
            ws.close()
    except Exception:
        pass
    def busy():
        return _win_locked(profile) if win and not pid else _pid_alive(pid)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 10 and busy():
        time.sleep(0.1)
    if busy():
        raise BrowserError("Ein anderer Chrome benutzt das murekapp-Profil "
                           "noch (%s). Bitte schließen."
                           % ("PID %d" % pid if pid else profile))


class Browser:
    """Ein laufender Chrome mit einem gesteuerten Mureka-Tab."""

    def __init__(self, headless: bool = True, url: str = START_URL,
                 lang: str = "de-DE"):
        exe = chrome_install.installed_exe()
        if exe is None:
            raise BrowserError("Chrome for Testing ist nicht installiert")
        self.headless = headless
        base = chrome_install.base_dir()
        self.profile = base / "profile"
        self.profile.mkdir(parents=True, exist_ok=True)
        close_running(self.profile)
        port_file = self.profile / "DevToolsActivePort"
        try:
            port_file.unlink()
        except OSError:
            pass
        args = [str(exe)]
        if headless:
            args.append("--headless=new")
        args += ["--disable-blink-features=AutomationControlled",
                 "--remote-debugging-port=0",
                 "--user-data-dir=%s" % self.profile,
                 "--no-first-run", "--no-default-browser-check",
                 "--window-size=1400,1000",
                 "--autoplay-policy=no-user-gesture-required",
                 "--disable-background-networking",
                 "--disable-component-update",
                 "--disable-features=Translate,MediaRouter",
                 "--password-store=basic", "--use-mock-keychain",
                 "--lang=%s" % lang, "about:blank"]
        if headless:
            # kopflos spielt niemand etwas ab — stumm bleibt stumm
            args.append("--mute-audio")
        kw = {}
        if sys.platform == "win32":
            kw["creationflags"] = 0x08000000
        self.child = subprocess.Popen(args, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, **kw)
        t0 = time.monotonic()
        while True:
            try:
                lines = port_file.read_text().splitlines()
                if len(lines) >= 2:
                    port, path = int(lines[0]), lines[1].strip()
                    break
            except (OSError, ValueError):
                pass
            if self.child.poll() is not None:
                raise BrowserError("Chrome hat sich sofort beendet "
                                   "(läuft er schon mit diesem Profil?)")
            if time.monotonic() - t0 > 30:
                self.child.kill()
                raise BrowserError("Chrome antwortet nicht")
            time.sleep(0.05)
        self.conn = Connection("ws://127.0.0.1:%d%s" % (port, path))
        product = self.conn.call("Browser.getVersion").get("product", "")
        self.major = product.split("/")[1].split(".")[0] if "/" in product \
            else "150"
        self._load_cv = threading.Condition()
        self._loaded = 0
        self.conn.on_event(self._event)
        self._open_tab(url, lang)

    # ------------------------------------------------------------------ Tab
    def _open_tab(self, url, lang):
        c = self.conn
        targets = c.call("Target.getTargets")["targetInfos"]
        page = next((t for t in targets if t["type"] == "page"), None)
        if page:
            self.target = page["targetId"]
        else:
            self.target = c.call("Target.createTarget",
                                 {"url": "about:blank"})["targetId"]
        self.sid = c.call("Target.attachToTarget",
                          {"targetId": self.target,
                           "flatten": True})["sessionId"]
        for m in ("Page.enable", "Runtime.enable"):
            c.call(m, {}, self.sid)
        if self.headless:
            # Kopflos verriete sich Chrome sonst als "HeadlessChrome"
            lang0 = lang.split("-")[0]
            mac = sys.platform != "win32"
            c.call("Network.setUserAgentOverride", {
                "userAgent": _ua(self.major),
                "acceptLanguage": ",".join([lang, lang0, "en"]),
                "platform": "MacIntel" if mac else "Win32",
                "userAgentMetadata": {
                    "brands": [
                        {"brand": "Google Chrome", "version": self.major},
                        {"brand": "Chromium", "version": self.major},
                        {"brand": "Not=A?Brand", "version": "24"}],
                    "fullVersion": self.major + ".0.0.0",
                    "platform": "macOS" if mac else "Windows",
                    "platformVersion": "14.0.0" if mac else "10.0.0",
                    "architecture": "arm" if "arm" in (
                        chrome_install.platform_id() or "") else "x86",
                    "model": "", "mobile": False}}, self.sid)
        c.call("Page.addScriptToEvaluateOnNewDocument",
               {"source": HEADER_HOOK}, self.sid)
        if self.headless:
            c.call("Emulation.setFocusEmulationEnabled", {"enabled": True},
                   self.sid)
        self.navigate(url)

    def _event(self, method, params, sid):
        if method == "Page.loadEventFired" and sid == self.sid:
            with self._load_cv:
                self._loaded += 1
                self._load_cv.notify_all()

    def navigate(self, url: str, timeout: float = 45.0) -> None:
        with self._load_cv:
            n = self._loaded
        self.conn.call("Page.navigate", {"url": url}, self.sid)
        with self._load_cv:
            self._load_cv.wait_for(lambda: self._loaded > n, timeout)

    def bring_to_front(self):
        try:
            self.conn.call("Page.bringToFront", {}, self.sid)
        except CDPError:
            pass

    # ------------------------------------------------------------ Skripte
    def eval(self, js: str, timeout: float = 60.0):
        """JavaScript im Mureka-Tab ausführen (Promises werden abgewartet)
        und den Wert als Python-Objekt liefern."""
        r = self.conn.call("Runtime.evaluate", {
            "expression": js, "returnByValue": True, "awaitPromise": True,
            "timeout": int(timeout * 1000)}, self.sid, timeout + 5)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            text = (d.get("exception") or {}).get("description") or \
                d.get("text") or "JavaScript-Fehler"
            raise BrowserError(text.splitlines()[0])
        return r.get("result", {}).get("value")

    def url(self) -> str:
        try:
            return self.eval("location.href", 5) or ""
        except Exception:
            return ""

    # ------------------------------------------------------------- Ende
    def alive(self) -> bool:
        return self.conn.alive and self.child.poll() is None

    def shutdown(self):
        try:
            self.conn.call("Browser.close", timeout=3)
        except Exception:
            pass
        t0 = time.monotonic()
        while time.monotonic() - t0 < 8.0 and self.child.poll() is None:
            time.sleep(0.05)
        if self.child.poll() is None:
            self.child.kill()
        self.conn.close()
