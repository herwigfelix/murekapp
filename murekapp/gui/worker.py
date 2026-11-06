# worker.py — Browser-Arbeit im Hintergrund, Ergebnisse zurück in den
# wx-Hauptthread. Die Oberfläche friert so nie ein, auch wenn Mureka
# zehn Sekunden für eine Antwort braucht.

from __future__ import annotations

import traceback
from concurrent.futures import ThreadPoolExecutor

import wx

_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="murekapp")


def run(fn, done=None, fail=None, *args, **kw):
    """fn(*args, **kw) im Hintergrund; danach done(ergebnis) bzw.
    fail(ausnahme) im Hauptthread."""
    def job():
        try:
            res = fn(*args, **kw)
        except Exception as e:      # noqa: BLE001 — alles an die Oberfläche
            traceback.print_exc()
            if fail:
                wx.CallAfter(fail, e)
            return
        if done:
            wx.CallAfter(done, res)
    return _pool.submit(job)


def shutdown():
    _pool.shutdown(wait=False, cancel_futures=True)
