# library_panel.py — Seite "Bibliothek": eigene Songs ansehen, abspielen,
# herunterladen, verlängern, remixen, umbenennen, in den Papierkorb legen.

from __future__ import annotations

import os
import subprocess
import sys

import wx

from .. import api, i18n
from ..i18n import _
from ..settings import cache_dir
from . import worker
from .dialogs import (KINDS, MP3_FILES, ExtendDialog, confirm_cost, error,
                      fmt_ms, labeled)

STATE_TEXT = {1: _("wird erzeugt"), 2: _("wird erzeugt"), 3: _("fertig")}


def song_line(s: dict) -> str:
    st = s.get("generate_state")
    state = STATE_TEXT.get(st, _("fehlgeschlagen") if st in api.STATE_FAILED
                           else _("Status %s") % st)
    parts = [s.get("title") or _("ohne Titel")]
    if st == api.STATE_DONE:
        parts.append(fmt_ms(s.get("duration_milliseconds")))
    else:
        parts.append(state)
    if s.get("model"):
        parts.append(s["model"])
    desc = (s.get("description") or "").strip()
    if desc:
        parts.append(desc[:80])
    return " – ".join(parts)


# So heißen die Standardordner im deutschen Finder (richtet sich nach der
# Systemsprache, nicht nach der Sprache von murekapp).
FINDER_NAMES = {"Music": "Musik", "Documents": "Dokumente",
                "Desktop": "Schreibtisch", "Downloads": "Downloads",
                "Movies": "Filme", "Pictures": "Bilder"}


def folder_name(path: str) -> str:
    """Ordner so benennen, wie man ihn im Finder findet:
    ~/Music/murekapp → „Musik › murekapp“ (im Benutzerordner)."""
    home = os.path.expanduser("~")
    path = os.path.abspath(path)
    if path != home and not path.startswith(home + os.sep):
        return path
    parts = os.path.relpath(path, home).split(os.sep)
    if sys.platform == "darwin" and parts and parts[0] != "." and \
            i18n.system_lang() == "de":
        parts[0] = FINDER_NAMES.get(parts[0], parts[0])
    return " › ".join(p for p in parts if p != ".") or _("Benutzerordner")


def open_with_system(path: str):
    if sys.platform == "darwin":
        subprocess.Popen(["open", path])
    elif sys.platform == "win32":
        os.startfile(path)                     # noqa: S606
    else:
        subprocess.Popen(["xdg-open", path])


class LibraryPanel(wx.Panel):
    def __init__(self, parent, frame):
        super().__init__(parent)
        self.frame = frame
        self.shown: list = []
        s = wx.BoxSizer(wx.VERTICAL)
        self.search = labeled(self, s, _("&Suchen (Titel oder Style):"),
                              wx.SearchCtrl(self))
        self.list = labeled(self, s, _("&Songs:"), wx.ListBox(self), 2)
        self.more = wx.Button(self, label=_("Weitere Songs &laden"))
        self.more.SetName(_("Weitere Songs laden"))
        self.more.Bind(wx.EVT_BUTTON, lambda e: self.frame.load_more_songs())
        self.more.Disable()
        s.Add(self.more, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.details = labeled(self, s, _("&Details:"), wx.TextCtrl(
            self, style=wx.TE_MULTILINE | wx.TE_READONLY), 1)
        row = wx.WrapSizer()
        for label, fn in ((_("&Abspielen"), self.on_play),
                          (_("&Herunterladen (MP3)"), self.on_download),
                          (_("&Verlängern …"), self.on_extend),
                          (_("&Remix …"), self.on_remix),
                          (_("Als Re&ference nutzen"), self.on_reference),
                          (_("Ähnlichen Song &erstellen"), self.on_similar),
                          (_("&Umbenennen …"), self.on_rename),
                          (_("In den &Papierkorb"), self.on_trash),
                          (_("Aktualisieren (F5)"), lambda e:
                           self.frame.refresh_songs())):
            b = wx.Button(self, label=label)
            b.Bind(wx.EVT_BUTTON, fn)
            row.Add(b, 0, wx.ALL, 4)
        s.Add(row, 0, wx.ALL, 4)
        self.SetSizer(s)
        self.search.Bind(wx.EVT_TEXT, lambda e: self.show(self.frame.songs))
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self.on_select())
        self.list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_play)
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_key)
        self.list.Bind(wx.EVT_CONTEXT_MENU, self.on_menu)
        self._detail_cache: dict = {}

    @property
    def mureka(self):
        return self.frame.mureka

    # --------------------------------------------------------------- Liste
    def set_more(self, more: bool):
        """„Weitere Songs laden“ nur anbieten, wenn Mureka mehr hat."""
        if self.more.HasFocus() and not more:
            self.list.SetFocus()
        self.more.Enable(more)

    def show(self, songs, select_id=None):
        keep = {"song_id": select_id} if select_id else self.selected()
        q = self.search.GetValue().strip().lower()
        self.shown = [x for x in songs if not q or q in (
            (x.get("title") or "") + " " + (x.get("description") or "")
        ).lower()]
        self.list.Set([song_line(x) for x in self.shown]
                      or [_("(keine Songs)")])
        idx = 0
        if keep:
            for i, x in enumerate(self.shown):
                if x["song_id"] == keep["song_id"]:
                    idx = i
                    break
        if self.shown:
            self.list.SetSelection(idx)
            self.on_select()

    def selected(self) -> dict | None:
        i = self.list.GetSelection()
        return self.shown[i] if 0 <= i < len(self.shown) else None

    def need(self, done_only=True) -> dict | None:
        s = self.selected()
        if not s:
            error(self, _("Bitte erst einen Song auswählen."))
            return None
        if done_only and s.get("generate_state") != api.STATE_DONE:
            error(self, _("Dieser Song ist noch nicht fertig."))
            return None
        return s

    def on_select(self):
        s = self.selected()
        if not s:
            self.details.SetValue("")
            return
        self.details.SetValue(self._detail_text(s, None))
        sid = s["song_id"]
        if s.get("generate_state") != api.STATE_DONE:
            return
        if sid in self._detail_cache:
            self.details.SetValue(self._detail_text(
                s, self._detail_cache[sid]))
            return

        def done(d):
            self._detail_cache[sid] = d or {}
            cur = self.selected()
            if cur and cur["song_id"] == sid:
                self.details.SetValue(self._detail_text(s, d))
        worker.run(self.mureka.song_detail, done, None, sid)

    @staticmethod
    def _detail_text(s, d):
        lines = [_("Titel: %s") % (s.get("title") or ""),
                 _("Länge: %s") % fmt_ms(s.get("duration_milliseconds")),
                 _("Modell: %s") % (s.get("model") or "?"),
                 _("Style: %s") % (s.get("description") or ""),
                 _("Genres: %s") % ", ".join(s.get("genres") or []),
                 _("Stimmung: %s") % ", ".join(s.get("moods") or []),
                 _("Tempo: %s BPM") % (s.get("bpm") or "?")]
        lyr = (d or {}).get("lyrics") if d else None
        if lyr:
            lines += ["", _("Lyrics:"), lyr]
        elif d is None and s.get("generate_state") == api.STATE_DONE:
            lines += ["", _("(Lyrics werden geladen …)")]
        return "\n".join(lines)

    def on_key(self, evt):
        k = evt.GetKeyCode()
        if k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.on_play(evt)
        elif k in (wx.WXK_DELETE, wx.WXK_BACK):
            self.on_trash(evt)
        elif k == wx.WXK_F2:
            self.on_rename(evt)
        elif k == wx.WXK_F5:
            self.frame.refresh_songs()
        else:
            evt.Skip()

    def on_menu(self, evt):
        m = wx.Menu()
        for label, fn in ((_("Abspielen"), self.on_play),
                          (_("Herunterladen (MP3)"), self.on_download),
                          (_("Verlängern …"), self.on_extend),
                          (_("Remix …"), self.on_remix),
                          (_("Als Reference nutzen"), self.on_reference),
                          (_("Ähnlichen Song erstellen"), self.on_similar),
                          (_("Umbenennen …"), self.on_rename),
                          (_("In den Papierkorb"), self.on_trash)):
            it = m.Append(wx.ID_ANY, label)
            self.Bind(wx.EVT_MENU, fn, it)
        self.PopupMenu(m)
        m.Destroy()

    # ------------------------------------------------------------- Aktionen
    def _fetch(self, s, target, then, what, out=None):
        self.frame.status("%s: %s …" % (what, s.get("title")))

        def prog(got, total):
            if total:
                wx.CallAfter(self.frame.status, "%s: %d %%" % (
                    what, got * 100 // total), False)
        worker.run(self.mureka.download_mp3, then,
                   lambda e: error(self, e), s, target, prog, out)

    def on_play(self, evt):
        s = self.need()
        if not s:
            return
        path = os.path.join(cache_dir(), "%s.mp3" % s["song_id"])
        if os.path.exists(path):
            open_with_system(path)
            return

        def done(p):
            os.replace(p, path)
            self.frame.status(_("Wird im Standard-Player abgespielt."))
            open_with_system(path)
        self._fetch(s, str(cache_dir() / "dl"), done, _("Laden"))

    def on_download(self, evt):
        s = self.need()
        if not s:
            return
        st = self.frame.settings
        folder = st["download_dir"]
        os.makedirs(folder, exist_ok=True)
        dlg = wx.FileDialog(self, _("Song speichern unter"), folder,
                            api.safe_filename(s.get("title")) + ".mp3",
                            MP3_FILES,
                            wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
        ok = dlg.ShowModal() == wx.ID_OK
        out = dlg.GetPath()
        dlg.Destroy()
        if not ok:
            return
        if not out.lower().endswith(".mp3"):
            out += ".mp3"
        # nächstes Mal im selben Ordner anfangen
        st["download_dir"] = os.path.dirname(out)
        st.save()

        def done(p):
            self.frame.status(_("Gespeichert: %s im Ordner %s.") % (
                os.path.basename(p), folder_name(os.path.dirname(p))))
        self._fetch(s, folder, done, _("Herunterladen"), out)

    def on_extend(self, evt):
        s = self.need()
        if not s:
            return
        dlg = ExtendDialog(self, self.mureka, s)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        start, lyrics = dlg.values()
        dlg.Destroy()
        cost = self.frame.model_cost(s.get("model"))
        if self.frame.settings.get("confirm_credits", False) and \
                not confirm_cost(self, _(
                    "Verlängern von „%s“ (voraussichtlich 2 Songs)")
                    % s["title"], cost,
                                 self.frame.credits):
            return
        self.frame.status(_("Verlängerung wird gesendet …"))

        def done(r):
            if r.get("dry_run"):
                self.frame.status(_("Trockenlauf: nichts gesendet."))
                return
            self.frame.status(_("Verlängerung gesendet (ca. %d Credits) – "
                              "Fortschritt in der Bibliothek.") % cost)
            self.frame.after_generate()
        worker.run(self.mureka.extend, done,
                   lambda e: error(self, e, _("Verlängern fehlgeschlagen")),
                   s, start, lyrics)

    def on_remix(self, evt):
        s = self.need()
        if not s:
            return
        if not s.get("allow_remix", True):
            error(self, _("Für diesen Song ist Remix nicht erlaubt."))
            return
        self.frame.status(_("Remix wird vorbereitet …"))
        cp = self.frame.create

        def done(d):
            cp.fill_from(d.get("title", ""), d.get("lyrics", ""),
                         (d.get("prompt") or {}).get("content", ""))
            kind = next(i for i, k in enumerate(KINDS)
                        if k[1] == api.CT_REMIX)
            cp.mode.SetSelection(0)
            cp._mode_changed()
            cp.apply_source(kind, {"object": d.get("remix") or {},
                                   "prompt": "", "lyrics": "", "title": ""})
            self.frame.status(_("Remix vorbereitet – Lyrics und Style "
                              "anpassen, dann „Song erstellen“."))
            self.frame.show_create()
        worker.run(self.mureka.remix_song, done,
                   lambda e: error(self, e, _("Remix nicht möglich")),
                   s["song_id"])

    def on_reference(self, evt):
        s = self.need()
        if not s:
            return
        cp = self.frame.create
        kind = next(i for i, k in enumerate(KINDS)
                    if k[1] == api.CT_REFERENCE)

        def pre(dlg):
            dlg.src.SetSelection(1)
            dlg._fill()
            for i, x in enumerate(dlg.songs):
                if x["song_id"] == s["song_id"]:
                    dlg.list.SetSelection(i)
                    dlg._sel()
        self.frame.show_create()
        cp.on_source(None, kind=kind, preselect=pre)

    def on_similar(self, evt):
        s = self.need()
        if not s:
            return
        d = self._detail_cache.get(s["song_id"]) or {}
        self.frame.create.fill_from(s.get("title", ""), d.get("lyrics", ""),
                                    s.get("description", ""))
        self.frame.show_create()

    def on_rename(self, evt):
        s = self.need(done_only=False)
        if not s:
            return
        dlg = wx.TextEntryDialog(self, _("Neuer Titel (max. 50 Zeichen):"),
                                 _("Song umbenennen"), s.get("title") or "")
        if dlg.ShowModal() == wx.ID_OK and dlg.GetValue().strip():
            title = dlg.GetValue().strip()[:50]
            worker.run(self.mureka.rename_song,
                       lambda r: self.frame.refresh_songs(),
                       lambda e: error(self, e), s, title)
        dlg.Destroy()

    def on_trash(self, evt):
        s = self.need(done_only=False)
        if not s:
            return
        if wx.MessageBox(_("„%s“ in den Papierkorb legen?") % s.get("title"),
                         _("Papierkorb"), wx.YES_NO | wx.NO_DEFAULT,
                         self) != wx.YES:
            return
        worker.run(self.mureka.trash_song,
                   lambda r: self.frame.refresh_songs(),
                   lambda e: error(self, e), s["song_id"])
