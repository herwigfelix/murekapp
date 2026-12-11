# dialogs.py — die Dialoge von murekapp. Nur native wx-Steuerelemente,
# jedes mit Beschriftung davor, damit Screenreader sie vorlesen.

from __future__ import annotations

import sys

import wx

from .. import api
from ..i18n import _
from . import worker


def fmt_ms(ms) -> str:
    s = int((ms or 0) / 1000)
    return "%d:%02d" % (s // 60, s % 60)


# Dateifilter immer mit mindestens zwei Einträgen: wxPython 4.2.5 auf macOS
# wirft bei nur einem Filter beim Bestätigen von FileDialog.ShowModal()
# eine Assertion ("wxArrayString: index out of bounds") – der Dialog geht
# zu und es passiert nichts.
MP3_FILES = _("MP3-Dateien (*.mp3)|*.mp3|Alle Dateien (*.*)|*.*")
AUDIO_FILES = (_("Audio (*.mp3;*.wav;*.m4a)|*.mp3;*.wav;*.m4a|"
               "Alle Dateien (*.*)|*.*"))


def plain(text: str) -> str:
    """Knopfbeschriftung ohne &-Kürzel auf dem Mac. wxOSX macht aus
    „&v“ ein Befehl-V für den Knopf – das schluckt Einfügen, Kopieren,
    Alles auswählen usw. und könnte (Befehl-E = „Song &erstellen“ auf einer
    anderen Seite) sogar unbemerkt Credits ausgeben. Auf Windows/Linux
    bleiben die Alt-Kürzel."""
    return text.replace("&", "") if sys.platform == "darwin" else text


def plain_buttons(win: wx.Window):
    """plain() auf alle Knöpfe unter win anwenden (nach dem Aufbau)."""
    if sys.platform != "darwin":
        return
    for w in win.GetChildren():
        if isinstance(w, wx.AnyButton) and "&" in w.GetLabel():
            w.SetLabel(plain(w.GetLabel()))
        plain_buttons(w)


def labeled(parent, sizer, text, ctrl, prop=0):
    """Beschriftung + Steuerelement untereinander; der Name des Elements
    wird zusätzlich gesetzt (VoiceOver liest ihn als Bezeichnung)."""
    lbl = wx.StaticText(parent, label=text)
    ctrl.SetName(text.replace("&", "").rstrip(":"))
    sizer.Add(lbl, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
    sizer.Add(ctrl, prop, wx.EXPAND | wx.ALL, 8)
    return ctrl


def confirm_cost(parent, what: str, cost: int, credits) -> bool:
    msg = (_("%s kostet %d Credits.\nDein Guthaben: %s Credits.\n\nWirklich "
           "starten?") % (what, cost, credits if credits is not None else "?"))
    dlg = wx.MessageDialog(parent, msg, _("Credits werden verbraucht"),
                           wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION)
    dlg.SetYesNoLabels(plain(_("&Starten")), plain(_("&Abbrechen")))
    ok = dlg.ShowModal() == wx.ID_YES
    dlg.Destroy()
    return ok


def error(parent, text, title=_("Fehler")):
    wx.MessageBox(str(text), title, wx.OK | wx.ICON_ERROR, parent)


# ---------------------------------------------------------------- Style-Tags
class TagDialog(wx.Dialog):
    """Murekas Style-Tags (Genres, Stimmungen, Stimmen) zum Ankreuzen."""

    NAMES = {"genres": _("Genres"), "moods": _("Stimmungen"),
             "vocals": _("Gesang")}

    def __init__(self, parent, tags: dict, current: str):
        super().__init__(parent, title=_("Style-Tags auswählen"),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        have = {t.strip().lower() for t in current.split(",") if t.strip()}
        s = wx.BoxSizer(wx.VERTICAL)
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.lists = []
        for key in ("genres", "moods", "vocals"):
            items = tags.get(key) or []
            if not items:
                continue
            col = wx.BoxSizer(wx.VERTICAL)
            lb = wx.CheckListBox(self, choices=items, size=(200, 320))
            labeled(self, col, "&" + self.NAMES.get(key, key) + ":", lb, 1)
            for i, t in enumerate(items):
                if t.lower() in have:
                    lb.Check(i)
            self.lists.append(lb)
            row.Add(col, 1, wx.EXPAND)
        s.Add(row, 1, wx.EXPAND)
        s.Add(wx.StaticText(self, label=_("Leertaste kreuzt an. Die Tags "
                            "werden an den Style-Text angehängt.")),
              0, wx.ALL, 8)
        s.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), 0,
              wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(s)
        plain_buttons(self)
        self.CentreOnParent()

    def chosen(self) -> list[str]:
        out = []
        for lb in self.lists:
            out += [lb.GetString(i) for i in lb.GetCheckedItems()]
        return out


# ------------------------------------------------------------- Audio-Vorlage
KINDS = [  # (Anzeigename, control_type, max Länge s, min Länge s)
    (_("Reference – Stil eines Stücks übernehmen"), api.CT_REFERENCE, 30, 1),
    (_("Remix – Melodie behalten, neu interpretieren"), api.CT_REMIX, 480, 10),
    (_("Vocal – Stimme übernehmen"), api.CT_VOCAL, 60, 10),
    (_("Melody – Melodie-Idee übernehmen"), api.CT_MELODY, 30, 1),
]


class SourceDialog(wx.Dialog):
    """Audio-Vorlage wählen: hochgeladene Datei, eigener Song oder neue
    Datei; dazu den Ausschnitt in Sekunden. Ergebnis: self.result."""

    def __init__(self, parent, mureka, kind_index: int, resources: list,
                 songs: list):
        name, self.ct, self.max_s, self.min_s = KINDS[kind_index]
        super().__init__(parent,
                         title=_("Audio-Vorlage: ") + name.split(" –")[0],
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.mureka = mureka
        self.resources = resources
        self.songs = [x for x in songs if x.get("generate_state") ==
                      api.STATE_DONE]
        self.result = None
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label=name), 0, wx.ALL, 8)
        self.src = wx.RadioBox(self, label=_("Quelle"),
                               choices=[_("Hochgeladene Datei"),
                                        _("Eigener Song"),
                                        _("Neue Datei hochladen")],
                               majorDimension=1)
        s.Add(self.src, 0, wx.EXPAND | wx.ALL, 8)
        self.list = labeled(self, s, _("&Auswahl:"),
                            wx.ListBox(self, size=(520, 220)), 1)
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.start = wx.SpinCtrlDouble(self, min=0, max=3600, inc=1,
                                       initial=0)
        self.end = wx.SpinCtrlDouble(self, min=0, max=3600, inc=1,
                                     initial=self.max_s)
        for lbl, c in ((_("Ausschnitt &Start (Sekunden):"), self.start),
                       (_("Ausschnitt &Ende (Sekunden):"), self.end)):
            col = wx.BoxSizer(wx.VERTICAL)
            labeled(self, col, lbl, c)
            row.Add(col, 1)
        s.Add(row, 0, wx.EXPAND)
        self.hint = wx.StaticText(self, label=self._hint())
        s.Add(self.hint, 0, wx.ALL, 8)
        btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        self.ok = self.FindWindowById(wx.ID_OK)
        s.Add(btns, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(s)
        plain_buttons(self)
        self.src.Bind(wx.EVT_RADIOBOX, lambda e: self._fill())
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self._sel())
        self.Bind(wx.EVT_BUTTON, self._on_ok, id=wx.ID_OK)
        self.path = None
        self._fill()
        self.CentreOnParent()

    def _hint(self):
        return (_("Länge des Ausschnitts: %d bis %d Sekunden.")
                % (self.min_s, self.max_s))

    def _items(self):
        return self.resources if self.src.GetSelection() == 0 else self.songs

    def _fill(self):
        self.list.Clear()
        if self.src.GetSelection() == 2:
            dlg = wx.FileDialog(self, _("Audiodatei wählen"),
                                wildcard=AUDIO_FILES,
                                style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
            if dlg.ShowModal() == wx.ID_OK:
                self.path = dlg.GetPath()
                try:
                    dur = api.audio_duration_ms(self.path)
                except Exception as e:      # noqa: BLE001
                    error(self, e)
                    self.path = None
                    self.src.SetSelection(0)
                    return self._fill()
                self.list.Append("%s (%s)" % (self.path.rsplit("/", 1)[-1],
                                              fmt_ms(dur)))
                self.list.SetSelection(0)
                self._set_range(dur)
            else:
                self.src.SetSelection(0)
                return self._fill()
            dlg.Destroy()
            return
        for it in self._items():
            self.list.Append("%s (%s)" % (it.get("title") or _("ohne Titel"),
                                          fmt_ms(it.get(
                                              "duration_milliseconds"))))
        if self.list.GetCount():
            self.list.SetSelection(0)
            self._sel()

    def _set_range(self, dur_ms):
        dur = (dur_ms or 0) / 1000
        self.start.SetValue(0)
        self.end.SetValue(min(dur, self.max_s) if dur else self.max_s)

    def _sel(self):
        i = self.list.GetSelection()
        items = self._items()
        if 0 <= i < len(items) and self.src.GetSelection() < 2:
            self._set_range(items[i].get("duration_milliseconds"))

    def _on_ok(self, evt):
        a, b = self.start.GetValue(), self.end.GetValue()
        if b - a < self.min_s or b - a > self.max_s + 0.5:
            error(self, self._hint(), _("Ausschnitt passt nicht"))
            return
        i = self.list.GetSelection()
        mode = self.src.GetSelection()
        if i < 0:
            error(self, _("Bitte erst etwas auswählen."))
            return
        item = None if mode == 2 else self._items()[i]
        self.ok.Disable()
        self._title = self.GetTitle()
        self.SetTitle(self._title + _(" – wird vorbereitet …"))
        start_ms, end_ms = int(a * 1000), int(b * 1000)
        m, ct, path = self.mureka, self.ct, self.path

        def work():
            res_id = song_id = None
            if mode == 2:
                res_id = m.upload(path, ct)["id"]
            elif mode == 0:
                res_id = item["id"]
            else:
                song_id = item["song_id"]
            if ct == api.CT_REMIX and song_id:
                # eigener Song: Murekas "Remix"-Menüpunkt (ganzer Song)
                d = m.remix_song(song_id)
                return {"object": d.get("remix") or {}, "prompt":
                        (d.get("prompt") or {}).get("content", ""),
                        "lyrics": d.get("lyrics", ""),
                        "title": d.get("title", "")}
            u = m.use_resource(ct, resource_id=res_id, song_id=song_id,
                               start_ms=start_ms, end_ms=end_ms)
            obj = u["object"]
            return {"object": obj, "prompt": u["prompt"],
                    "lyrics": obj.get("lyrics", "") if ct == api.CT_REMIX
                    else "", "title": obj.get("title", "")}

        def done(r):
            self.result = r
            self.EndModal(wx.ID_OK)

        def fail(e):
            self.ok.Enable()
            self.SetTitle(self._title)
            error(self, e)

        worker.run(work, done, fail)


# ------------------------------------------------------------------- Extend
class ExtendDialog(wx.Dialog):
    """Song ab einer Stelle mit neuen Lyrics verlängern."""

    def __init__(self, parent, mureka, song: dict):
        super().__init__(parent, title=_("Song verlängern: %s")
                         % song.get("title", ""),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.mureka, self.song = mureka, song
        dur = (song.get("duration_milliseconds") or 0) / 1000
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label=_("Länge des Songs: %s. Murekas "
                            "Extend unterstützt Englisch, Spanisch, "
                            "Portugiesisch, Chinesisch, Japanisch und "
                            "Koreanisch am besten.") % fmt_ms(dur * 1000)),
              0, wx.ALL, 8)
        self.start = labeled(self, s, _("Verlängern ab &Sekunde:"),
                             wx.SpinCtrlDouble(self, min=0, max=max(dur, 1),
                                               inc=1, initial=dur))
        self.lyrics = labeled(self, s, _("&Lyrics für die Verlängerung "
                              "(max. 3000 Zeichen):"),
                              wx.TextCtrl(self, style=wx.TE_MULTILINE,
                                          size=(560, 260)), 1)
        self.lyrics.SetMaxLength(3000)
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.b_auto = wx.Button(self, label=_("Lyrics von der &KI schreiben "
                                "lassen"))
        row.Add(self.b_auto, 0, wx.ALL, 4)
        s.Add(row)
        s.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), 0,
              wx.EXPAND | wx.ALL, 8)
        self.FindWindowById(wx.ID_OK).SetLabel(plain(_("&Verlängern")))
        self.SetSizerAndFit(s)
        plain_buttons(self)
        self.b_auto.Bind(wx.EVT_BUTTON, self._auto)
        self.CentreOnParent()

    def _auto(self, evt):
        self.b_auto.Disable()
        self.b_auto.SetLabel(_("KI schreibt …"))
        m, song, have = self.mureka, self.song, self.lyrics.GetValue()

        def work():
            base = have
            if not base:
                base = (m.song_detail(song["song_id"]) or {}).get(
                    "lyrics", "") or ""
            return m.continue_lyrics(base, whole=True,
                                     title=song.get("title"))[1]

        def done(text):
            self.lyrics.SetValue((have + "\n" if have else "") + text)
            self._reset()
            self.lyrics.SetFocus()

        def fail(e):
            self._reset()
            error(self, e)

        worker.run(work, done, fail)

    def _reset(self):
        self.b_auto.Enable()
        self.b_auto.SetLabel(plain(_("Lyrics von der &KI schreiben lassen")))

    def values(self):
        return int(self.start.GetValue() * 1000), self.lyrics.GetValue()
