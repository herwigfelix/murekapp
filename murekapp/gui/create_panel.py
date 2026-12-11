# create_panel.py — Seite "Erstellen": Lyrics, Style, Stimme, Modell,
# Audio-Vorlage (Reference/Remix/Vocal/Melody) und der Erstellen-Knopf.

from __future__ import annotations

import wx

from .. import api
from ..i18n import _
from . import worker
from .dialogs import (KINDS, SourceDialog, TagDialog, confirm_cost, error,
                      labeled, plain)

GENDERS = [(_("Automatisch"), ""), (_("Weiblich"), "female"),
           (_("Männlich"), "male")]


class CreatePanel(wx.ScrolledWindow):
    def __init__(self, parent, frame):
        super().__init__(parent)
        self.SetScrollRate(0, 20)
        self.frame = frame
        self.models: list = []
        self.source = None          # (kind_index, Ergebnis aus SourceDialog)
        s = wx.BoxSizer(wx.VERTICAL)

        self.mode = wx.RadioBox(self, label=_("Art des Songs"),
                                choices=[_("Mit &Gesang"), _("&Instrumental")])
        s.Add(self.mode, 0, wx.EXPAND | wx.ALL, 8)

        self.title = labeled(self, s, _("&Titel (max. 50 Zeichen):"),
                             wx.TextCtrl(self))
        self.title.SetMaxLength(50)

        self.lyrics_label = wx.StaticText(self, label=_("&Lyrics (max. 5000 "
                                          "Zeichen, leer = KI schreibt sie "
                                          "beim Erstellen):"))
        s.Add(self.lyrics_label, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.lyrics = wx.TextCtrl(self, style=wx.TE_MULTILINE,
                                  size=(-1, 200))
        self.lyrics.SetName("Lyrics")
        self.lyrics.SetMaxLength(5000)
        s.Add(self.lyrics, 1, wx.EXPAND | wx.ALL, 8)
        row = wx.WrapSizer()
        self.b_idea = self._btn(row, _("Lyrics aus &Idee erzeugen …"),
                                self.on_lyrics_idea)
        self.b_finish = self._btn(row, _("Lyrics &fertigschreiben"),
                                  lambda e: self.on_continue(True))
        self.b_line = self._btn(row, _("&Nächste Zeile"),
                                lambda e: self.on_continue(False))
        self.b_opt = self._btn(row, _("Lyrics &optimieren"), self.on_optimize)
        s.Add(row, 0, wx.LEFT, 4)
        self.lyric_btns = [self.b_idea, self.b_finish, self.b_line,
                           self.b_opt]

        self.style = labeled(self, s, _("&Style – Genre, Stimmung, "
                             "Instrumente (max. 1000 Zeichen):"),
                             wx.TextCtrl(self, style=wx.TE_MULTILINE,
                                         size=(-1, 90)))
        self.style.SetMaxLength(1000)
        row = wx.WrapSizer()
        self._btn(row, _("Style-&Tags …"), self.on_tags)
        self.b_enh = self._btn(row, _("Enhance: &verbessern"),
                               lambda e: self.on_enhance(False))
        self.b_sur = self._btn(row, _("Enhance: über&raschen"),
                               lambda e: self.on_enhance(True))
        s.Add(row, 0, wx.LEFT, 4)

        grid = wx.FlexGridSizer(2, 2, 4, 12)
        grid.AddGrowableCol(1)
        self.gender = wx.Choice(self, choices=[g[0] for g in GENDERS])
        self.gender.SetSelection(0)
        self.model = wx.Choice(self)
        for lbl, c in ((_("St&imme:"), self.gender),
                       (_("&Modell:"), self.model)):
            grid.Add(wx.StaticText(self, label=lbl), 0,
                     wx.ALIGN_CENTER_VERTICAL)
            c.SetName(lbl.replace("&", "").rstrip(":"))
            grid.Add(c, 1, wx.EXPAND)
        s.Add(grid, 0, wx.EXPAND | wx.ALL, 8)

        box = wx.StaticBoxSizer(wx.VERTICAL, self,
                                _("Audio-Vorlage (optional)"))
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.kind = wx.Choice(box.GetStaticBox(),
                              choices=[k[0] for k in KINDS])
        self.kind.SetSelection(0)
        self.kind.SetName(_("Art der Vorlage"))
        row.Add(self.kind, 1, wx.ALL, 4)
        self.b_src = wx.Button(box.GetStaticBox(),
                               label=_("Vorlage &wählen …"))
        self.b_nosrc = wx.Button(box.GetStaticBox(),
                                 label=_("Vorlage &entfernen"))
        row.Add(self.b_src, 0, wx.ALL, 4)
        row.Add(self.b_nosrc, 0, wx.ALL, 4)
        box.Add(row, 0, wx.EXPAND)
        self.src_text = wx.StaticText(box.GetStaticBox(),
                                      label=_("Keine Vorlage gewählt."))
        box.Add(self.src_text, 0, wx.ALL, 6)
        s.Add(box, 0, wx.EXPAND | wx.ALL, 8)

        self.b_create = wx.Button(self, label=_("Song &erstellen"))
        s.Add(self.b_create, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)

        self.mode.Bind(wx.EVT_RADIOBOX, lambda e: self._mode_changed())
        self.b_src.Bind(wx.EVT_BUTTON, self.on_source)
        self.b_nosrc.Bind(wx.EVT_BUTTON, lambda e: self.set_source(None))
        self.b_create.Bind(wx.EVT_BUTTON, self.on_create)
        self.model.Bind(wx.EVT_CHOICE, lambda e: self._show_cost())
        self.set_source(None)

    def _btn(self, sizer, label, handler):
        b = wx.Button(self, label=label)
        b.Bind(wx.EVT_BUTTON, handler)
        sizer.Add(b, 0, wx.ALL, 4)
        return b

    @property
    def mureka(self):
        return self.frame.mureka

    # -------------------------------------------------------------- Daten
    def set_models(self, models, default):
        self.models = models
        self.model.Clear()
        want = self.frame.settings.get("model") or default.get("model")
        sel = 0
        for i, m in enumerate(models):
            self.model.Append(_("%s – %d Credits pro Auftrag (2 Songs) – %s")
                              % (m.get("display_name"), api.request_cost(m),
                                 m.get("description", "")))
            if m.get("model") == want:
                sel = i
        if models:
            self.model.SetSelection(sel)
        self._show_cost()

    def _show_cost(self):
        """Preis steht direkt auf dem Knopf — statt einer Rückfrage bei
        jedem Auftrag (die gibt es nur noch, wenn im Menü eingeschaltet)."""
        cost = api.request_cost(self.current_model())
        self.b_create.SetLabel(plain(_("Song &erstellen (%d Credits)") % cost
                                     if cost else _("Song &erstellen")))
        self.Layout()

    def current_model(self) -> dict:
        i = self.model.GetSelection()
        return self.models[i] if 0 <= i < len(self.models) else {}

    def _mode_changed(self):
        inst = self.mode.GetSelection() == 1
        for w in [self.lyrics, self.gender] + self.lyric_btns:
            w.Enable(not inst)

    # ------------------------------------------------------ Lyrics-Helfer
    def _busy(self, btn, text):
        old = btn.GetLabel()
        btn.Disable()
        btn.SetLabel(text)
        self.frame.status(_("KI arbeitet …"))

        def restore():
            if btn:
                btn.SetLabel(old)
                btn.Enable(self.mode.GetSelection() == 0 or
                           btn not in self.lyric_btns)
            self.frame.status("")
        return restore

    def on_lyrics_idea(self, evt):
        dlg = wx.TextEntryDialog(self, _("Worum soll das Lied gehen? (Thema, "
                                 "Geschichte, Stimmung — max. 200 Zeichen)"),
                                 _("Lyrics aus Idee erzeugen"),
                                 style=wx.OK | wx.CANCEL | wx.TE_MULTILINE)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        idea = dlg.GetValue().strip()[:200]
        dlg.Destroy()
        if self.lyrics.GetValue().strip() and wx.MessageBox(
                _("Die vorhandenen Lyrics werden ersetzt. Fortfahren?"),
                _("Lyrics ersetzen"), wx.YES_NO | wx.NO_DEFAULT,
                self) != wx.YES:
            return
        restore = self._busy(self.b_idea, _("KI schreibt Lyrics …"))

        def done(r):
            restore()
            title, lyrics = r
            self.lyrics.SetValue(lyrics)
            if title and not self.title.GetValue().strip():
                self.title.SetValue(title[:50])
            self.frame.status(_("Lyrics erzeugt: %s") % (title or ""))
            self.lyrics.SetFocus()

        worker.run(self.mureka.generate_lyrics, done,
                   lambda e: (restore(), error(self, e)), idea)

    def on_continue(self, whole):
        text = self.lyrics.GetValue()
        btn = self.b_finish if whole else self.b_line
        restore = self._busy(btn, _("KI schreibt …"))
        title = self.title.GetValue().strip() or None

        def done(r):
            restore()
            new_title, part = r
            sep = "" if not text or text.endswith("\n") else "\n"
            self.lyrics.SetValue(text + sep + part)
            self.lyrics.SetInsertionPointEnd()
            if new_title and not self.title.GetValue().strip():
                self.title.SetValue(new_title[:50])
            self.lyrics.SetFocus()

        worker.run(self.mureka.continue_lyrics, done,
                   lambda e: (restore(), error(self, e)), text, whole, title)

    def on_optimize(self, evt):
        text = self.lyrics.GetValue().strip()
        if not text:
            error(self, _("Erst Lyrics eingeben."), _("Nichts zu optimieren"))
            return
        restore = self._busy(self.b_opt, _("KI optimiert …"))

        def done(new):
            restore()
            self.lyrics.SetValue(new)
            self.frame.status(_("Lyrics optimiert."))
            self.lyrics.SetFocus()

        worker.run(self.mureka.optimize_lyrics, done,
                   lambda e: (restore(), error(self, e)), text)

    # ------------------------------------------------------- Style-Helfer
    def on_tags(self, evt):
        tags = self.frame.style_tags
        if not tags:
            error(self, _("Die Tag-Liste ist noch nicht geladen."))
            return
        dlg = TagDialog(self, tags, self.style.GetValue())
        if dlg.ShowModal() == wx.ID_OK:
            cur = [t.strip() for t in self.style.GetValue().split(",")
                   if t.strip()]
            low = {c.lower() for c in cur}
            cur += [t for t in dlg.chosen() if t.lower() not in low]
            self.style.SetValue(", ".join(cur))
        dlg.Destroy()
        self.style.SetFocus()

    def on_enhance(self, surprise):
        style = self.style.GetValue().strip()
        btn = self.b_sur if surprise else self.b_enh
        restore = self._busy(btn, _("KI verbessert …"))
        remix = bool(self.source and KINDS[self.source[0]][1] == api.CT_REMIX)

        def done(new):
            restore()
            self.style.SetValue(new)
            self.frame.status(_("Style verbessert."))
            self.style.SetFocus()

        worker.run(self.mureka.enhance_style, done,
                   lambda e: (restore(), error(self, e)), style,
                   self.lyrics.GetValue(), surprise, remix)

    # ------------------------------------------------------ Audio-Vorlage
    def on_source(self, evt, kind=None, preselect=None):
        k = self.kind.GetSelection() if kind is None else kind
        self.kind.SetSelection(k)
        dlg = SourceDialog(self, self.mureka, k, self.frame.resources,
                           self.frame.songs)
        if preselect:
            preselect(dlg)
        if dlg.ShowModal() == wx.ID_OK and dlg.result:
            self.apply_source(k, dlg.result)
        dlg.Destroy()

    def apply_source(self, kind, r):
        self.set_source((kind, r))
        ct = KINDS[kind][1]
        if r.get("prompt") and not self.style.GetValue().strip():
            self.style.SetValue(r["prompt"])
        if ct == api.CT_REMIX:
            if r.get("lyrics") and not self.lyrics.GetValue().strip():
                self.lyrics.SetValue(r["lyrics"])
            if r.get("title") and not self.title.GetValue().strip():
                self.title.SetValue(r["title"][:50])
            # Mureka erzeugt Remixe mit V9/V8 — passendes Modell vorwählen
            for i, m in enumerate(self.models):
                if "remix" in (m.get("supported_control_types") or []):
                    self.model.SetSelection(i)
                    break
            self._show_cost()

    def set_source(self, src):
        self.source = src
        if not src:
            self.src_text.SetLabel(_("Keine Vorlage gewählt."))
            self.b_nosrc.Disable()
        else:
            k, r = src
            o = r.get("object") or {}
            self.src_text.SetLabel(_("%s: %s (%d Sekunden)") % (
                KINDS[k][0].split(" –")[0], o.get("title", "?"),
                int((o.get("duration_milliseconds") or 0) / 1000)))
            self.b_nosrc.Enable()
        self.Layout()

    # ----------------------------------------------------------- Erstellen
    def on_create(self, evt):
        inst = self.mode.GetSelection() == 1
        lyrics = self.lyrics.GetValue().strip()
        style = self.style.GetValue().strip()
        model = self.current_model()
        cost = api.request_cost(model)
        kw = {"title": self.title.GetValue().strip(), "style": style,
              "instrumental": inst, "model": model.get("model", ""),
              "lyrics": lyrics,
              "gender": GENDERS[self.gender.GetSelection()][1]}
        if self.source:
            k, r = self.source
            key = {api.CT_REFERENCE: "refer", api.CT_REMIX: "remix",
                   api.CT_VOCAL: "vocal", api.CT_MELODY: "motif"}[KINDS[k][1]]
            kw[key] = r.get("object")
            if key == "remix":
                kw["remix"] = dict(kw["remix"], prompt={"content": style})
        if not inst and not lyrics and not style:
            error(self, _("Bitte Lyrics oder einen Style eingeben (oder "
                  "„Instrumental“ wählen)."), _("Zu wenig Angaben"))
            return
        what = (_("Ein Instrumental-Auftrag mit %s (2 Songs à %d Credits)")
                if inst else
                _("Ein Gesangs-Auftrag mit %s (2 Songs à %d Credits)")) % (
            model.get("display_name", "?"),
            int(model.get("required_credits") or 0))
        if self.frame.settings.get("confirm_credits", False) and \
                not confirm_cost(self, what, cost, self.frame.credits):
            return
        self.b_create.Disable()
        self.frame.status(_("Auftrag wird gesendet …"))

        def done(r):
            self.b_create.Enable()
            if r.get("dry_run"):
                self.frame.status(_("Trockenlauf: nichts gesendet."))
                return
            self.frame.status(_("Auftrag gesendet (%d Credits) – Fortschritt "
                              "in der Bibliothek.") % cost)
            self.frame.after_generate()

        def fail(e):
            self.b_create.Enable()
            self.frame.status("")
            error(self, e, _("Erstellen fehlgeschlagen"))

        worker.run(lambda: self.mureka.generate(**kw), done, fail)

    def fill_from(self, title="", lyrics="", style=""):
        """Formular vorbelegen (z. B. "Ähnlichen Song erstellen")."""
        self.title.SetValue(title[:50])
        self.lyrics.SetValue(lyrics)
        self.style.SetValue(style)
