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
from .cdp import CDPError, Connection, Disconnected
from . import i18n
from .i18n import _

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


def _send_close(profile: Path) -> None:
    """Browser.close über eine frische DevTools-Verbindung schicken."""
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
    _send_close(profile)

    def busy():
        return _win_locked(profile) if win and not pid else _pid_alive(pid)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 10 and busy():
        time.sleep(0.1)
    if busy():
        raise BrowserError(_("Ein anderer Chrome benutzt das murekapp-Profil "
                           "noch (%s). Bitte schließen.")
                           % ("PID %d" % pid if pid else profile))


class Browser:
    """Ein laufender Chrome mit einem gesteuerten Mureka-Tab."""

    def __init__(self, headless: bool = True, url: str = START_URL,
                 lang: str | None = None, auto_restart: bool | None = None):
        if chrome_install.installed_exe() is None:
            raise BrowserError(_("Chrome for Testing ist nicht installiert"))
        self.headless = headless
        self.start_url = url
        self.lang = lang or i18n.browser_lang()
        # Kopflos startet murekapp Chrome selbst neu, wenn die Verbindung
        # abreißt; den sichtbaren Login-Chrome schließt der Nutzer ja evtl.
        # absichtlich.
        self.auto_restart = headless if auto_restart is None else auto_restart
        # on_reconnect(state) mit state "lost" / "ok" / "failed" — läuft im
        # Hintergrundthread (GUI: wx.CallAfter).
        self.on_reconnect = None
        self.profile = chrome_install.base_dir() / "profile"
        self.profile.mkdir(parents=True, exist_ok=True)
        self._load_cv = threading.Condition()
        self._loaded = 0
        self._restart_lock = threading.Lock()
        self._gen = 0              # zählt Neustarts
        self._closed = False
        self._launch()

    def _launch(self):
        """Chrome starten, verbinden und den Mureka-Tab öffnen."""
        exe = chrome_install.installed_exe()
        if exe is None:
            raise BrowserError(_("Chrome for Testing ist nicht installiert"))
        headless, lang = self.headless, self.lang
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
                raise BrowserError(_("Chrome hat sich sofort beendet "
                                   "(läuft er schon mit diesem Profil?)"))
            if time.monotonic() - t0 > 30:
                self.child.kill()
                raise BrowserError(_("Chrome antwortet nicht"))
            time.sleep(0.05)
        self.conn = Connection("ws://127.0.0.1:%d%s" % (port, path))
        try:
            product = self.conn.call("Browser.getVersion").get("product", "")
            self.major = product.split("/")[1].split(".")[0] \
                if "/" in product else "150"
            self.conn.on_event(self._event)
            self._open_tab(self.start_url, lang)
        except Exception:
            self._kill()
            raise

    def _kill(self):
        """Den aktuellen Chrome ohne Umstände loswerden."""
        try:
            self.conn.close()
        except Exception:
            pass
        try:
            if self.child.poll() is None:
                self.child.kill()
                self.child.wait(5)
        except Exception:
            pass

    def _reconnect(self, gen: int) -> None:
        """Verbindung verloren: Chrome neu starten (gleiches Profil, also
        weiterhin angemeldet). Mehrere Threads können gleichzeitig scheitern
        — nur der erste startet neu, die anderen nehmen dann den neuen."""
        with self._restart_lock:
            if self._closed:
                raise BrowserError(_("Browser wurde beendet"))
            if self._gen != gen and self.alive():
                return                       # schon neu verbunden
            self._notify("lost")
            try:
                self.conn.close()
            except Exception:
                pass
            if self.child.poll() is None:
                # Chrome läuft noch, nur der WebSocket ist weg: sauber über
                # eine neue DevTools-Verbindung beenden (speichert Cookies)
                _send_close(self.profile)
                try:
                    self.child.wait(8)
                except subprocess.TimeoutExpired:
                    self.child.kill()
                    try:
                        self.child.wait(5)
                    except subprocess.TimeoutExpired:
                        pass
            try:
                self._launch()
            except Exception as e:
                self._gen += 1
                self._notify("failed")
                raise BrowserError(_("Browser-Verbindung getrennt, Neustart "
                                   "fehlgeschlagen: %s") % e) from e
            self._gen += 1
            if self._closed:             # während des Neustarts beendet
                self._close_now()
                raise BrowserError(_("Browser wurde beendet"))
            self._notify("ok")

    def _notify(self, state):
        fn = self.on_reconnect
        if fn:
            try:
                fn(state)
            except Exception:
                pass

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
    def eval(self, js: str, timeout: float = 60.0, retry: bool = True):
        """JavaScript im Mureka-Tab ausführen (Promises werden abgewartet)
        und den Wert als Python-Objekt liefern.

        Ist die Verbindung zu Chrome weg, startet Chrome neu und der Aufruf
        läuft noch einmal — außer bei retry=False, wenn er Chrome schon
        erreicht haben könnte (kostenpflichtige Aufträge nie doppelt!)."""
        gen = self._gen
        if self.auto_restart and not self._closed and not self.alive():
            self._reconnect(gen)
            gen = self._gen
        try:
            r = self._evaluate(js, timeout)
        except CDPError as e:
            if not (self.auto_restart and self._lost(e)):
                raise
            self._reconnect(gen)
            if not retry and (not isinstance(e, Disconnected) or e.sent):
                raise BrowserError(
                    _("Die Browser-Verbindung brach während des Aufrufs ab. "
                    "Sie ist wiederhergestellt, aber ob der Auftrag Mureka "
                    "noch erreicht hat, ist unklar — bitte erst in der "
                    "Bibliothek nachsehen (F5), bevor du es erneut "
                    "versuchst.")) from e
            r = self._evaluate(js, timeout)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            text = (d.get("exception") or {}).get("description") or \
                d.get("text") or _("JavaScript-Fehler")
            raise BrowserError(text.splitlines()[0])
        return r.get("result", {}).get("value")

    def _evaluate(self, js, timeout):
        return self.conn.call("Runtime.evaluate", {
            "expression": js, "returnByValue": True, "awaitPromise": True,
            "timeout": int(timeout * 1000)}, self.sid, timeout + 5)

    def _lost(self, e: CDPError) -> bool:
        """Ist Chrome bzw. der Tab weg (statt eines normalen Fehlers)?"""
        if isinstance(e, Disconnected) or not self.alive():
            return True
        msg = str(e).lower()
        return any(t in msg for t in ("target closed", "target crashed",
                                      "session with given id not found",
                                      "no session with given id"))

    def url(self) -> str:
        try:
            return self.eval("location.href", 5) or ""
        except Exception:
            return ""

    # ------------------------------------------------------------- Ende
    def alive(self) -> bool:
        return self.conn.alive and self.child.poll() is None

    def shutdown(self):
        self._closed = True          # ab jetzt kein automatischer Neustart
        self._close_now()

    def _close_now(self):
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
