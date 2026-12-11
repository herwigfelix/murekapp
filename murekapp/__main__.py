# python -m murekapp — startet die Oberfläche.
#   --selftest   prüft das (gebaute) Paket ohne Fenster, Netz und Ton

import os
import sys


def selftest() -> int:
    """Alle Module importierbar, Abhängigkeiten vollständig? Wird von
    compile.sh gegen die fertige .app ausgeführt."""
    import importlib
    errors = []
    mods = ["wx", "websocket", "requests", "certifi", "mutagen", "mutagen.mp3",
            "mutagen.wave", "mutagen.mp4", "murekapp.announce", "murekapp.cdp",
            "murekapp.browser", "murekapp.api", "murekapp.chrome_install",
            "murekapp.settings", "murekapp.i18n", "murekapp.lang_en",
            "murekapp.gui.main_frame", "murekapp.gui.create_panel",
            "murekapp.gui.library_panel", "murekapp.gui.uploads_panel",
            "murekapp.gui.dialogs", "murekapp.gui.worker"]
    for m in mods:
        try:
            importlib.import_module(m)
        except Exception as e:      # noqa: BLE001
            errors.append("%s: %s" % (m, e))
    try:
        import certifi
        if not os.path.isfile(certifi.where()):
            errors.append("certifi: CA-Datei fehlt")
        from murekapp import api, chrome_install
        if not chrome_install.platform_id():
            errors.append("chrome_install: Plattform unbekannt")
        from murekapp import i18n
        bad = i18n.check_table()
        if bad:
            errors.append("Übersetzungen: %s" % "; ".join(bad[:5]))
        import wx
        if not os.path.isfile(os.path.join(os.path.dirname(wx.__file__),
                                           "locale", "de", "LC_MESSAGES",
                                           "wxstd.mo")):
            errors.append("wx: deutscher Katalog (wxstd.mo) fehlt")
        if api.lyrics_text([{"user_input_tag": "[Verse]",
                             "rows": [{"text": "a"}]}]) != "[Verse]\na":
            errors.append("api.lyrics_text liefert Falsches")
    except Exception as e:          # noqa: BLE001
        errors.append("Prüfung: %s" % e)
    from murekapp import __version__
    if errors:
        lines = ["murekapp %s Selbsttest FEHLGESCHLAGEN:" % __version__]
        lines += ["  - %s" % e for e in errors]
    else:
        lines = ["murekapp %s Selbsttest ok (%d Module)." % (__version__,
                                                           len(mods))]
    # Windows-Paket ohne Konsole: sys.stdout ist None -> in Datei schreiben
    log = os.environ.get("MUREKAPP_SELFTEST_LOG")
    if log:
        with open(log, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    elif sys.stdout:
        print("\n".join(lines))
    return 1 if errors else 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if sys.platform == "win32":
        # scharfe Schrift auf hochauflösenden Bildschirmen
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:           # noqa: BLE001
            pass
    from murekapp import i18n
    i18n.apply_macos_bundle_lang()      # vor wx.App: Systemdialoge
    import wx
    from murekapp.gui.main_frame import MainFrame
    app = wx.App(False)
    app.SetAppName("murekapp")
    app.locale = i18n.apply_wx_locale()  # muss am Leben bleiben
    frame = MainFrame()
    frame.Show()
    wx.CallAfter(frame.start)
    app.MainLoop()


if __name__ == "__main__":
    main()
