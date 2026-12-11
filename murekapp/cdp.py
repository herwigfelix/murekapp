# cdp.py — Verbindung zum Chrome DevTools Protocol (wie klango4/net/webengine.py).
#
# Ein WebSocket auf 127.0.0.1, den ein eigener Thread liest. Aufrufe sind
# synchron mit Zeitlimit und dürfen aus beliebigen Threads kommen; Ereignisse
# gehen an registrierte Rückrufe (im Lesethread — kurz halten!).

from __future__ import annotations

import json
import threading

import websocket

from .i18n import _


class CDPError(Exception):
    pass


class Disconnected(CDPError):
    """Die Verbindung zu Chrome ist weg. sent: Der Aufruf könnte Chrome
    noch erreicht haben (dann nicht blind wiederholen)."""

    def __init__(self, sent: bool = False):
        super().__init__(_("Browser-Verbindung getrennt"))
        self.sent = sent


class Connection:
    def __init__(self, url: str):
        self.ws = websocket.create_connection(url, timeout=None,
                                              enable_multithread=True,
                                              suppress_origin=True)
        self.ws.settimeout(0.5)
        self.alive = True
        self._id = 0
        self._lock = threading.Lock()
        self._waiting: dict[int, dict] = {}
        self._cv = threading.Condition()
        self._handlers: list = []
        self._thread = threading.Thread(target=self._loop, daemon=True,
                                        name="murekapp-cdp")
        self._thread.start()

    def on_event(self, fn):
        """fn(method, params, session_id) für jedes Ereignis."""
        self._handlers.append(fn)

    def call(self, method: str, params: dict | None = None,
             session: str | None = None, timeout: float = 30.0) -> dict:
        if not self.alive:
            raise Disconnected(sent=False)
        with self._lock:
            self._id += 1
            mid = self._id
        msg = {"id": mid, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        with self._cv:
            self._waiting[mid] = None
        try:
            self.ws.send(json.dumps(msg))
        except Exception:
            self.alive = False
            with self._cv:
                self._waiting.pop(mid, None)
            raise Disconnected(sent=True) from None
        with self._cv:
            ok = self._cv.wait_for(
                lambda: self._waiting.get(mid) is not None or not self.alive,
                timeout)
            res = self._waiting.pop(mid, None)
        if res is None and not self.alive:
            raise Disconnected(sent=True)
        if not ok or res is None:
            raise CDPError(_("Zeitüberschreitung bei %s") % method)
        if "error" in res:
            raise CDPError("%s: %s" % (method, res["error"].get("message")))
        return res.get("result", {})

    def _loop(self):
        while self.alive:
            try:
                raw = self.ws.recv()
            except websocket.WebSocketTimeoutException:
                continue
            except Exception:
                break
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            if "id" in msg:
                with self._cv:
                    if msg["id"] in self._waiting:
                        self._waiting[msg["id"]] = msg
                        self._cv.notify_all()
            elif "method" in msg:
                for fn in list(self._handlers):
                    try:
                        fn(msg["method"], msg.get("params", {}),
                           msg.get("sessionId"))
                    except Exception:
                        pass
        self.alive = False
        with self._cv:
            self._cv.notify_all()

    def close(self):
        self.alive = False
        try:
            self.ws.close()
        except Exception:
            pass
