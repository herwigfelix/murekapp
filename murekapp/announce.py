# announce.py — Text vom Screenreader vorlesen lassen, ohne den Fokus zu
# verschieben. Die Statusleiste allein liest VoiceOver nicht vor; deshalb
# schickt murekapp wichtige Meldungen zusätzlich als Ansage.
#
# macOS: NSAccessibilityAnnouncementRequestedNotification über ctypes
# (kein pyobjc nötig). Andere Systeme: still nichts.

from __future__ import annotations

import ctypes
import sys

_ax = None


def _setup():
    global _ax
    if _ax is not None:
        return _ax
    _ax = False
    if sys.platform != "darwin":
        return _ax
    try:
        objc = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.dylib")
        appkit = ctypes.cdll.LoadLibrary(
            "/System/Library/Frameworks/AppKit.framework/AppKit")
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        send = objc.objc_msgSend

        def msg(argtypes):
            f = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p,
                                 ctypes.c_void_p, *argtypes)
            return f(ctypes.cast(send, ctypes.c_void_p).value)

        def const(name):
            return ctypes.c_void_p.in_dll(appkit, name).value

        post = appkit.NSAccessibilityPostNotificationWithUserInfo
        post.restype = None
        post.argtypes = [ctypes.c_void_p] * 3
        _ax = {
            "cls": objc.objc_getClass, "sel": objc.sel_registerName,
            "m0": msg([]), "m_str": msg([ctypes.c_char_p]),
            "m_long": msg([ctypes.c_long]),
            "m_obj2": msg([ctypes.c_void_p, ctypes.c_void_p]),
            "post": post,
            "note": const("NSAccessibilityAnnouncementRequestedNotification"),
            "k_text": const("NSAccessibilityAnnouncementKey"),
            "k_prio": const("NSAccessibilityPriorityKey"),
        }
    except (OSError, AttributeError, ValueError):
        _ax = False
    return _ax


def speak(text: str):
    """Ansage an VoiceOver; nur im wx-Hauptthread aufrufen."""
    ax = _setup()
    if not ax or not text:
        return
    try:
        cls, sel = ax["cls"], ax["sel"]
        app = ax["m0"](cls(b"NSApplication"), sel(b"sharedApplication"))
        s = ax["m_str"](cls(b"NSString"), sel(b"stringWithUTF8String:"),
                        text.encode("utf-8"))
        prio = ax["m_long"](cls(b"NSNumber"), sel(b"numberWithLong:"),
                            90)                   # NSAccessibilityPriorityHigh
        d = ax["m0"](cls(b"NSMutableDictionary"), sel(b"dictionary"))
        ax["m_obj2"](d, sel(b"setObject:forKey:"), s, ax["k_text"])
        ax["m_obj2"](d, sel(b"setObject:forKey:"), prio, ax["k_prio"])
        win = ax["m0"](app, sel(b"mainWindow")) or app
        ax["post"](win, ax["note"], d)
    except Exception:           # noqa: BLE001 — Ansage ist nur Zugabe
        pass
