# main_frame.py — Hauptfenster, Start (Chrome laden, anmelden) und das
# regelmäßige Nachsehen, ob laufende Songs fertig sind.

from __future__ import annotations

import os
import time

import wx

from .. import announce, api, chrome_install, i18n
from ..i18n import _
from ..browser import Browser
from ..settings import Settings
from . import worker
from .create_panel import CreatePanel
from .dialogs import error, plain_buttons
from .library_panel import LibraryPanel, folder_name, open_with_system
from .uploads_panel import UploadsPanel

LOGIN_URL = "https://www.mureka.ai/"
POLL_MS = 5000      # Nachsehen, solange Songs erzeugt werden
EXPECT_S = 60       # nach einem Auftrag höchstens so lange auf ihn warten


class LoginDialog(wx.Dialog):
    """Sichtbarer Chrome zum einmaligen Anmelden. Schließt sich selbst,
    sobald Mureka den Nutzer als angemeldet meldet."""

    def __init__(self, parent):
        super().__init__(parent, title=_("Bei Mureka anmelden"))
        s = wx.BoxSizer(wx.VERTICAL)
        self.text = wx.StaticText(self, label=(
            _("Chrome wird jetzt sichtbar geöffnet.\n\n"
            "Bitte melde dich dort bei Mureka an — z. B. über „Sign in“ oder "
            "indem du einmal auf „Create“ klickst, dann erscheint die "
            "Anmeldung.\n\n"
            "Sobald die Anmeldung erkannt ist, schließt sich Chrome und "
            "murekapp läuft unsichtbar im Hintergrund weiter. Das ist nur "
            "einmal nötig.")))
        self.text.Wrap(460)
        s.Add(self.text, 0, wx.ALL, 12)
        self.state = wx.StaticText(self, label=_("Chrome startet …"))
        s.Add(self.state, 0, wx.ALL, 12)
        b = wx.Button(self, wx.ID_CANCEL, _("Abbrechen"))
        s.Add(b, 0, wx.ALL | wx.ALIGN_RIGHT, 12)
        self.SetSizerAndFit(s)
        self.browser = None
        self.mureka = None
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._poll, self.timer)
        self.Bind(wx.EVT_WINDOW_DESTROY, lambda e: self.timer.Stop())
        self._polling = False
        worker.run(lambda: Browser(headless=False, url=LOGIN_URL),
                   self._started, self._failed)

    def _started(self, br):
        self.browser = br
        self.mureka = api.Mureka(br)
        self.state.SetLabel(_("Warte auf Anmeldung …"))
        self.timer.Start(2000)

    def _failed(self, e):
        error(self, e, _("Chrome ließ sich nicht starten"))
        self.EndModal(wx.ID_CANCEL)

    def _poll(self, evt):
        if self._polling or not self.mureka:
            return
        self._polling = True

        def done(ok):
            self._polling = False
            if ok and self.IsModal():
                self.timer.Stop()
                self.state.SetLabel(_("Angemeldet!"))
                self.EndModal(wx.ID_OK)
        worker.run(self.mureka.logged_in, done,
                   lambda e: setattr(self, "_polling", False))


class MainFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title="murekapp", size=(980, 820))
        self.settings = Settings()
        self.browser = None
        self.mureka = None
        self.credits = None
        self.models: list = []
        self.style_tags: dict = {}
        self.songs: list = []
        self.resources: list = []
        self._refreshing = False
        self._spoken = ""
        self._song_cursor = 0          # last_id für die nächste Seite
        self._song_more = False
        self._song_pages = 0           # so viele Seiten sind geladen
        self._expect_until = 0.0       # nach Auftrag: warten bis …
        self._known_feeds: set = set()

        self.CreateStatusBar(2)
        self.SetStatusWidths([-3, -1])
        self.nb = wx.Notebook(self)
        self.create = CreatePanel(self.nb, self)
        self.library = LibraryPanel(self.nb, self)
        self.uploads = UploadsPanel(self.nb, self)
        self.nb.AddPage(self.create, _("Erstellen"))
        self.nb.AddPage(self.library, _("Bibliothek"))
        self.nb.AddPage(self.uploads, _("Uploads"))
        self.nb.Disable()
        plain_buttons(self)
        self._menus()
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda e: self.refresh_songs(quiet=True),
                  self.timer)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.status(_("Starte …"))

    def _menus(self):
        mb = wx.MenuBar()
        f = wx.Menu()
        self.Bind(wx.EVT_MENU, lambda e: self.relogin(),
                  f.Append(wx.ID_ANY, _("Neu &anmelden …")))
        self.Bind(wx.EVT_MENU, self.on_open_dldir,
                  f.Append(wx.ID_ANY,
                           _("Download-Ordner ö&ffnen\tCtrl+Shift+O")))
        self.Bind(wx.EVT_MENU, self.on_dldir,
                  f.Append(wx.ID_ANY, _("Standard-&Download-Ordner wählen …")))
        self.m_confirm = f.AppendCheckItem(
            wx.ID_ANY, _("Vor Credit-Verbrauch &nachfragen"))
        self.m_confirm.Check(self.settings.get("confirm_credits", False))
        self.Bind(wx.EVT_MENU, self.on_confirm_toggle, self.m_confirm)
        # zweisprachig beschriftet: so findet man zurück, egal welche
        # Sprache gerade eingestellt ist
        lm = wx.Menu()
        cur = self.settings.get("language", "auto")
        for code, name in i18n.LANGS:
            it = lm.AppendRadioItem(wx.ID_ANY, name or _(
                "Automatisch (Systemsprache)"))
            it.Check(code == cur)
            self.Bind(wx.EVT_MENU, lambda e, c=code: self.on_language(c), it)
        f.AppendSubMenu(lm, "S&prache / Language")
        f.AppendSeparator()
        self.Bind(wx.EVT_MENU, lambda e: self.Close(),
                  f.Append(wx.ID_EXIT, _("&Beenden\tCtrl+Q")))
        v = wx.Menu()
        for i, name in enumerate((_("&Erstellen"), _("&Bibliothek"),
                                  _("&Uploads"))):
            it = v.Append(wx.ID_ANY, "%s\tCtrl+%d" % (name, i + 1))
            self.Bind(wx.EVT_MENU, lambda e, i=i: self.nb.SetSelection(i), it)
        v.AppendSeparator()
        self.Bind(wx.EVT_MENU, lambda e: self.refresh_all(),
                  v.Append(wx.ID_ANY, _("&Aktualisieren\tF5")))
        self.Bind(wx.EVT_MENU, lambda e: (self.nb.SetSelection(1),
                                          self.load_more_songs()),
                  v.Append(wx.ID_ANY, _("&Weitere Songs laden\tCtrl+L")))
        mb.Append(f, _("&Datei"))
        mb.Append(v, _("&Ansicht"))
        self.SetMenuBar(mb)

    # ---------------------------------------------------------- Statuszeile
    def status(self, text, speak=True):
        """Statuszeile setzen und – weil VoiceOver die Statusleiste nicht
        vorliest – als Ansage sprechen. Gleiche Meldung nicht doppelt
        (das Polling meldet alle 5 s dasselbe)."""
        self.SetStatusText(text, 0)
        if speak and text and text != self._spoken:
            announce.speak(text)
        if speak:
            self._spoken = text

    def show_credits(self):
        self.SetStatusText(_("%s Credits") % (self.credits
                                           if self.credits is not None
                                           else "?"), 1)

    def show_create(self):
        self.nb.SetSelection(0)

    # ---------------------------------------------------------------- Start
    def start(self):
        if chrome_install.installed_exe() is None:
            self._install_chrome()
        else:
            self._start_headless()

    def _install_chrome(self):
        if wx.MessageBox(_("murekapp braucht einmalig „Chrome for Testing“ "
                         "(ca. 185 MB). Jetzt herunterladen?"),
                         _("Browser herunterladen"), wx.YES_NO,
                         self) != wx.YES:
            self.Close()
            return
        dlg = wx.ProgressDialog(_("Browser herunterladen"),
                                _("Chrome for Testing wird geladen …"), 100,
                                self, wx.PD_APP_MODAL | wx.PD_AUTO_HIDE)

        def prog(got, total):
            if total:
                wx.CallAfter(dlg.Update, min(99, got * 100 // total))

        def done(v):
            dlg.Destroy()
            self._start_headless()

        def fail(e):
            dlg.Destroy()
            error(self, e, _("Download fehlgeschlagen"))
            self.Close()
        worker.run(chrome_install.install, done, fail, prog)

    def _start_headless(self):
        self.status(_("Verbinde mit Mureka …"))

        def work():
            br = Browser(headless=True)
            br.on_reconnect = self._on_reconnect
            m = api.Mureka(br)
            return br, m, m.logged_in()

        def done(r):
            self.browser, self.mureka, ok = r
            if ok:
                self._ready()
            else:
                self.browser.shutdown()
                self.browser = self.mureka = None
                self.login()

        worker.run(work, done, lambda e: (
            error(self, e, _("Chrome ließ sich nicht starten")),
            self.status(_("Keine Verbindung."))))

    def login(self):
        self.status(_("Anmeldung nötig."))
        dlg = LoginDialog(self)
        ok = dlg.ShowModal() == wx.ID_OK
        br = dlg.browser
        dlg.Destroy()

        def closed(_r):
            if ok:
                self._start_headless()
            else:
                self.status(_("Nicht angemeldet. Datei → Neu anmelden."))
        # sichtbaren Chrome sauber schließen (speichert die Anmeldung)
        worker.run(lambda: br and br.shutdown(), closed, closed)

    def relogin(self):
        self.timer.Stop()
        self.nb.Disable()
        br = self.browser
        self.browser = self.mureka = None
        worker.run(lambda: br and br.shutdown(), lambda _r: self.login(),
                   lambda e: self.login())

    def _on_reconnect(self, state):
        """Vom Browser (Hintergrundthread): Verbindung weg und wieder da."""
        text = {"lost": _("Browser-Verbindung getrennt – verbinde neu …"),
                "ok": _("Browser-Verbindung wiederhergestellt."),
                "failed": _("Neustart des Browsers fehlgeschlagen. murekapp "
                          "versucht es beim nächsten Aufruf erneut (F5).")
                }.get(state)

        def show():
            if text and self:
                self.status(text)
        wx.CallAfter(show)

    def _ready(self):
        self.nb.Enable()
        self.status(_("Verbunden."))
        self.refresh_all()
        self.create.title.SetFocus()

    # ------------------------------------------------------- Aktualisieren
    def refresh_all(self):
        if not self.mureka:
            return
        m = self.mureka

        def work():
            p = m.profile()
            models, default = m.models()
            return p, models, default, m.style_tags()

        def done(r):
            p, self.models, default, self.style_tags = r
            self.credits = p.get("credits")
            user = (p.get("user") or {})
            self.SetTitle("murekapp – %s (%s)" % (user.get("stage_name", ""),
                                                  user.get("vip_name", "")))
            self.show_credits()
            self.create.set_models(self.models, default)
        worker.run(work, done, lambda e: error(self, e))
        self.refresh_songs()
        self.refresh_resources()

    def _songs_info(self) -> str:
        if self._song_more:
            return (_("%d Songs geladen, weitere mit „Weitere Songs laden“.")
                    % len(self.songs))
        return _("%d Songs.") % len(self.songs)

    def refresh_songs(self, quiet=False):
        """Bibliothek neu laden. Leise (Polling während der Erzeugung) nur
        die erste Seite und mit den schon geladenen Songs zusammenführen;
        sonst so viele Seiten neu, wie schon geladen waren."""
        if not self.mureka or self._refreshing:
            return
        self._refreshing = True
        if not quiet:
            self.status(_("Lade Bibliothek …"))
        m = self.mureka
        pages = 1 if quiet else max(1, self._song_pages)

        def work():
            out, last, more, n = [], 0, True, 0
            for _n in range(pages):
                songs, last, more = m.song_page(None, last)
                out += songs
                n += 1
                if not more:
                    break
            return out, last, more, n

        def done(r):
            self._refreshing = False
            songs, last, more, n = r
            was_running = any(s.get("generate_state") in api.STATE_RUNNING
                              for s in self.songs)
            if quiet and self._song_pages > 1:
                # weiter hinten Geladenes behalten, Cursor bleibt
                feeds = {s.get("parent_feed_id") for s in songs}
                ids = {s.get("song_id") for s in songs}
                songs = songs + [s for s in self.songs
                                 if s.get("parent_feed_id") not in feeds
                                 and s.get("song_id") not in ids]
            else:
                self._song_cursor, self._song_more = last, more
                self._song_pages = n
            self.songs = songs
            self.library.show(songs)
            self.library.set_more(self._song_more)
            running = [s for s in songs
                       if s.get("generate_state") in api.STATE_RUNNING]
            if self._expect_until and any(
                    s.get("parent_feed_id") not in self._known_feeds
                    for s in songs):
                self._expect_until = 0       # neuer Auftrag ist da
            waiting = time.monotonic() < self._expect_until
            if running:
                self.status(_("%d Song(s) werden erzeugt …") % len(running))
            elif waiting:
                self.status(_("Warte auf den neuen Song …"))
            if running or waiting:
                if not self.timer.IsRunning():
                    self.timer.Start(POLL_MS)
            else:
                self.timer.Stop()
                if was_running:
                    self.status(_("Fertig! Neue Songs stehen in der "
                                "Bibliothek."))
                    wx.Bell()
                elif self._expect_until:
                    self._expect_until = 0
                    self.status(_("Der neue Song ist noch nicht in der "
                                "Liste. F5 lädt die Bibliothek neu."))
                elif not quiet:
                    self.status(self._songs_info())
            self.refresh_credits()

        def fail(e):
            self._refreshing = False
            if not quiet:
                error(self, e)
        worker.run(work, done, fail)

    def load_more_songs(self):
        """Nächste Seite der Bibliothek anhängen."""
        if not self.mureka or self._refreshing:
            return
        if not self._song_more:
            self.status(_("Keine weiteren Songs."))
            return
        self._refreshing = True
        self.status(_("Lade weitere Songs …"))
        m, cursor = self.mureka, self._song_cursor

        def done(r):
            self._refreshing = False
            songs, last, more = r
            ids = {s.get("song_id") for s in self.songs}
            new = [s for s in songs if s.get("song_id") not in ids]
            self._song_pages += 1
            self._song_more = more and bool(new)
            if last:
                self._song_cursor = last
            self.songs = self.songs + new
            self.library.show(self.songs,
                              select_id=new[0]["song_id"] if new else None)
            self.library.set_more(self._song_more)
            if new:
                self.status(_("%d weitere Songs. %s") % (len(new),
                                                      self._songs_info()))
            else:
                self.status(_("Keine weiteren Songs."))

        def fail(e):
            self._refreshing = False
            error(self, e)
        worker.run(lambda: m.song_page(None, cursor), done, fail)

    def refresh_credits(self):
        def done(p):
            self.credits = p.get("credits")
            self.show_credits()
        worker.run(self.mureka.profile, done, None)

    def refresh_resources(self):
        def done(res):
            self.resources = res
            self.uploads.show(res)
        worker.run(self.mureka.resources, done, None)

    def after_generate(self):
        """Nach einem Auftrag: Mureka listet den neuen Song oft erst nach
        einigen Sekunden. Deshalb so lange nachsehen (alle POLL_MS), bis er
        auftaucht – höchstens EXPECT_S Sekunden."""
        self.nb.SetSelection(1)
        self._known_feeds = {s.get("parent_feed_id") for s in self.songs}
        self._expect_until = time.monotonic() + EXPECT_S
        if not self.timer.IsRunning():
            self.timer.Start(POLL_MS)
        wx.CallLater(1500, self.refresh_songs, True)

    def model_cost(self, display_name) -> int:
        """Credits für einen Auftrag (2 Songs) mit dem Modell eines Songs;
        unbekannt -> das teuerste, damit die Rückfrage nie zu wenig nennt."""
        for m in self.models:
            if m.get("display_name") == display_name or \
                    m.get("model") == display_name:
                return api.request_cost(m)
        return max([api.request_cost(m) for m in self.models] or [0])

    # ---------------------------------------------------------- Einstellung
    def on_open_dldir(self, evt):
        d = self.settings["download_dir"]
        os.makedirs(d, exist_ok=True)
        open_with_system(d)

    def on_dldir(self, evt):
        dlg = wx.DirDialog(self, _("Ordner für heruntergeladene Songs"),
                           self.settings["download_dir"])
        if dlg.ShowModal() == wx.ID_OK:
            self.settings["download_dir"] = dlg.GetPath()
            self.settings.save()
            self.status(_("„Speichern unter“ beginnt jetzt im Ordner %s.")
                        % folder_name(dlg.GetPath()))
        dlg.Destroy()

    def on_confirm_toggle(self, evt):
        self.settings["confirm_credits"] = self.m_confirm.IsChecked()
        self.settings.save()

    def on_language(self, code):
        if code == self.settings.get("language", "auto"):
            return
        self.settings["language"] = code
        self.settings.save()
        i18n.apply_macos_bundle_lang(code)
        new = i18n.resolve(code)
        # in der NEUEN Sprache sagen, was passiert
        msg = ("Die Sprache wechselt beim nächsten Start von murekapp."
               if new == "de" else
               "The language changes the next time you start murekapp.")
        wx.MessageBox(msg, "murekapp", wx.OK | wx.ICON_INFORMATION, self)

    def on_close(self, evt):
        self.timer.Stop()
        i = self.create.model.GetSelection()
        if 0 <= i < len(self.models):
            self.settings["model"] = self.models[i].get("model", "")
            self.settings.save()
        if self.browser:
            self.status(_("Beende Chrome …"))
            try:
                self.browser.shutdown()
            except Exception:
                pass
        worker.shutdown()
        self.Destroy()
