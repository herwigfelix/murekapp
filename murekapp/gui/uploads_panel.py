# uploads_panel.py — Seite "Uploads": eigene Audiodateien bei Mureka
# (für Reference, Remix, Vocal, Melody).

from __future__ import annotations

import wx

from .. import api
from ..i18n import _
from . import worker
from .dialogs import AUDIO_FILES, KINDS, error, fmt_ms, labeled


class UploadsPanel(wx.Panel):
    def __init__(self, parent, frame):
        super().__init__(parent)
        self.frame = frame
        s = wx.BoxSizer(wx.VERTICAL)
        self.list = labeled(self, s, _("&Hochgeladene Audiodateien:"),
                            wx.ListBox(self), 1)
        row = wx.WrapSizer()
        for label, fn in ((_("Datei &hochladen …"), self.on_upload),
                          (_("Verwenden als …"), self.on_use),
                          (_("&Umbenennen …"), self.on_rename),
                          (_("&Löschen"), self.on_delete),
                          (_("Aktualisieren"), lambda e:
                           self.frame.refresh_resources())):
            b = wx.Button(self, label=label)
            b.Bind(wx.EVT_BUTTON, fn)
            row.Add(b, 0, wx.ALL, 4)
        s.Add(row, 0, wx.ALL, 4)
        s.Add(wx.StaticText(self, label=_("Erlaubt sind MP3, WAV und M4A. "
                            "Mit dem Hochladen akzeptierst du Murekas "
                            "Hinweise zu Uploads.")), 0, wx.ALL, 8)
        self.SetSizer(s)
        self.list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_use)
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_key)

    @property
    def mureka(self):
        return self.frame.mureka

    def show(self, resources):
        keep = self.list.GetSelection()
        self.list.Set(["%s (%s)" % (r.get("title") or _("ohne Titel"),
                                    fmt_ms(r.get("duration_milliseconds")))
                       for r in resources] or [_("(noch nichts hochgeladen)")])
        if resources:
            self.list.SetSelection(min(max(keep, 0), len(resources) - 1))

    def selected(self):
        i = self.list.GetSelection()
        res = self.frame.resources
        if 0 <= i < len(res):
            return res[i]
        error(self, _("Bitte erst eine Datei auswählen."))
        return None

    def on_key(self, evt):
        k = evt.GetKeyCode()
        if k in (wx.WXK_DELETE, wx.WXK_BACK):
            self.on_delete(evt)
        elif k == wx.WXK_F2:
            self.on_rename(evt)
        elif k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.on_use(evt)
        else:
            evt.Skip()

    def on_upload(self, evt):
        dlg = wx.FileDialog(self, _("Audiodatei hochladen"),
                            wildcard=AUDIO_FILES,
                            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        path = dlg.GetPath()
        dlg.Destroy()
        self.frame.status(_("Lade hoch: %s …") % path.rsplit("/", 1)[-1])

        def done(r):
            self.frame.status(_("Hochgeladen: %s") % r.get("title"))
            self.frame.refresh_resources()
        worker.run(self.mureka.upload, done,
                   lambda e: error(self, e, _("Upload fehlgeschlagen")),
                   path, api.CT_REFERENCE)

    def on_use(self, evt):
        r = self.selected()
        if not r:
            return
        dlg = wx.SingleChoiceDialog(self, _("Wofür soll „%s“ verwendet "
                                    "werden?") % r.get("title"),
                                    _("Verwenden als"), [k[0] for k in KINDS])
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        kind = dlg.GetSelection()
        dlg.Destroy()
        rid = r["id"]

        def pre(d):
            d.src.SetSelection(0)
            d._fill()
            for i, x in enumerate(d.resources):
                if x["id"] == rid:
                    d.list.SetSelection(i)
                    d._sel()
        self.frame.show_create()
        self.frame.create.on_source(None, kind=kind, preselect=pre)

    def on_rename(self, evt):
        r = self.selected()
        if not r:
            return
        dlg = wx.TextEntryDialog(self, _("Neuer Name:"), _("Umbenennen"),
                                 r.get("title") or "")
        if dlg.ShowModal() == wx.ID_OK and dlg.GetValue().strip():
            worker.run(self.mureka.rename_resource,
                       lambda x: self.frame.refresh_resources(),
                       lambda e: error(self, e), r["id"],
                       dlg.GetValue().strip()[:60])
        dlg.Destroy()

    def on_delete(self, evt):
        r = self.selected()
        if not r:
            return
        if wx.MessageBox(_("„%s“ bei Mureka löschen?") % r.get("title"),
                         _("Löschen"), wx.YES_NO | wx.NO_DEFAULT,
                         self) != wx.YES:
            return
        worker.run(self.mureka.delete_resource,
                   lambda x: self.frame.refresh_resources(),
                   lambda e: error(self, e), r["id"])
