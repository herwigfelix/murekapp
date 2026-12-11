# api.py — alles, was Mureka kann, als Python-Methoden.
#
# Jeder Aufruf läuft als fetch() im (kopflosen) Mureka-Tab: dieselben Cookies,
# dieselben X-…-Kopfzeilen wie die Website selbst — murekapp klickt nur
# schneller, als ein Mensch es könnte. Endpunkte und Felder: docs/API.md.
#
# Kostenpflichtig (Credits!) sind NUR: generate(), extend(). Alles andere
# (Lyrics, Enhance, Uploads, Bibliothek, Download MP3) ist kostenlos.
# MUREKAPP_DRYRUN=1: generate()/extend() schicken nichts, sondern legen die
# Anfrage in Mureka.dry_log ab (für Tests ohne Credit-Verbrauch).

from __future__ import annotations

import base64
import email.utils
import hashlib
import hmac
import json
import mimetypes
import os
import uuid
from pathlib import Path

import requests

from .i18n import _

CDN = "https://static-cos.mureka.ai/"

# control_type von resource/use: wofür ein Upload verwendet wird
CT_REFERENCE = 1     # "Reference": Stil eines Stücks übernehmen (max. 30 s)
CT_MELODY = 2        # "Melody"/Motif
CT_VOCAL = 3         # "Vocal": Stimme
CT_REMIX = 11        # "Remix": eigenes Stück neu interpretieren (10–480 s)

# Jeder Auftrag erzeugt zwei Varianten; model/list nennt den Preis PRO SONG
# ("{credit} gold per song") — ein Auftrag kostet also das Doppelte.
SONGS_PER_REQUEST = 2

# generate_state eines Songs
STATE_RUNNING = (1, 2)
STATE_DONE = 3
STATE_FAILED = (4, 6, 10, 11)

JS_HELPER = r"""(function(){
if (window.__mk) return;
function hdrs(){
  var h = Object.assign({'X-App-Name': 'Mureka'}, window.__mkHeaders || {});
  h['X-Auth-Timestamp'] = String(Date.now());
  return h;
}
window.__mk = {
  call: async function(method, path, data) {
    data = Object.assign({time: Date.now()}, data || {});
    var url = path, opt = {method: method, credentials: 'include', headers: hdrs()};
    if (method === 'GET') {
      var q = new URLSearchParams();
      Object.keys(data).forEach(function(k){ var v = data[k]; if (v !== undefined && v !== null) q.append(k, v); });
      url += '?' + q.toString();
    } else {
      opt.headers['content-type'] = 'application/json';
      opt.body = JSON.stringify(data);
    }
    var r = await fetch(url, opt), t = await r.text();
    try { return JSON.parse(t); } catch (e) { return {code: -r.status, msg: t.slice(0, 300)}; }
  },
  stream: async function(path, data) {
    var h = hdrs(); h['content-type'] = 'application/json'; h['accept'] = 'text/event-stream';
    var r = await fetch(path, {method: 'POST', credentials: 'include', headers: h, body: JSON.stringify(data)});
    var t = await r.text();
    if ((r.headers.get('content-type') || '').indexOf('event-stream') < 0) {
      try { return {error: JSON.parse(t)}; } catch (e) { return {error: {code: -r.status, msg: t.slice(0, 300)}}; }
    }
    var ev = [];
    t.split(/\r?\n\r?\n/).forEach(function(block){
      var e = {event: 'message', data: ''};
      block.split(/\r?\n/).forEach(function(line){
        if (line.indexOf('event:') === 0) e.event = line.slice(6).trim();
        else if (line.indexOf('data:') === 0) e.data += line.slice(5).replace(/^ /, '');
      });
      if (e.data) ev.push(e);
    });
    return {events: ev};
  }
};
})();"""


class MurekaError(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


class NotLoggedIn(MurekaError):
    pass


def cdn_url(key: str) -> str:
    if not key:
        return ""
    if key.startswith("http"):
        return key
    return CDN + key.lstrip("/")


def safe_filename(title: str | None) -> str:
    return "".join("_" if c in '\\/:*?"<>|' else c
                   for c in (title or "song")).strip() or "song"


def request_cost(model: dict) -> int:
    """Credits für einen Auftrag (zwei Songs) mit diesem Modell."""
    return int(model.get("required_credits") or 0) * SONGS_PER_REQUEST


def lyrics_text(sections) -> str:
    """song/detail liefert Lyrics als Abschnitte mit Zeilen und Zeitmarken —
    daraus wieder normalen Lyrics-Text machen."""
    if isinstance(sections, str):
        return sections
    out = []
    for sec in sections or []:
        lines = []
        if sec.get("user_input_tag"):
            lines.append(sec["user_input_tag"])
        lines += [r.get("text", "") for r in sec.get("rows") or []]
        out.append("\n".join(lines))
    return "\n\n".join(out).strip()


def audio_duration_ms(path: str) -> int:
    from mutagen import File as MFile
    f = MFile(path)
    if f is None or not getattr(f, "info", None):
        raise MurekaError(_("Audiodatei nicht lesbar: %s") % path)
    return int(round(f.info.length * 1000))


class Mureka:
    def __init__(self, browser):
        self.browser = browser
        self._workspace = None
        self.dry_run = bool(os.environ.get("MUREKAPP_DRYRUN"))
        self.dry_log: list = []

    def _costly(self, path: str, body: dict) -> dict:
        if self.dry_run:
            self.dry_log.append((path, body))
            return {"dry_run": True, "feed": {}}
        # retry=False: reißt die Browser-Verbindung mitten im Auftrag ab,
        # wird er NICHT automatisch noch einmal geschickt (doppelte Credits)
        return self.call("POST", path, body, 120, retry=False)

    # ------------------------------------------------------------ Grundlagen
    def _run(self, expr: str, timeout=90, retry=True):
        return self.browser.eval(JS_HELPER + "\n" + expr, timeout, retry)

    def call(self, method: str, path: str, data: dict | None = None,
             timeout=90, retry=True):
        r = self._run("window.__mk.call(%s, %s, %s)" % (
            json.dumps(method), json.dumps(path), json.dumps(data or {})),
            timeout, retry)
        if not isinstance(r, dict):
            raise MurekaError(_("Unerwartete Antwort von %s") % path)
        code = r.get("code")
        if code in (0, 200):
            return r.get("data")
        msg = r.get("msg") or _("Fehler %s") % code
        if code in (401, 403, -401, -403, 1001, 1002, 1003, 6001, 9001):
            raise NotLoggedIn(msg, code)
        raise MurekaError(msg, code)

    def stream(self, path: str, data: dict, timeout=180) -> list:
        r = self._run("window.__mk.stream(%s, %s)" % (
            json.dumps(path), json.dumps(data)), timeout)
        if not isinstance(r, dict):
            raise MurekaError(_("Unerwartete Antwort von %s") % path)
        if "error" in r:
            e = r["error"] or {}
            raise MurekaError(e.get("msg") or _("Fehler"), e.get("code"))
        out = []
        for e in r.get("events", []):
            if e["event"] == "error":
                try:
                    d = json.loads(e["data"])
                except ValueError:
                    d = {"msg": e["data"]}
                raise MurekaError(d.get("msg") or _("Fehler"), d.get("code"))
            if e["event"] == "done":
                continue
            try:
                out.append((e["event"], json.loads(e["data"])))
            except ValueError:
                pass
        return out

    # ---------------------------------------------------------- Konto, Listen
    def profile(self) -> dict:
        return self.call("GET", "/api/pgc/profile")

    def logged_in(self) -> bool:
        try:
            p = self.profile()
        except MurekaError:
            return False
        return bool(p and p.get("user") and p["user"].get("user_id"))

    def models(self) -> tuple[list, dict]:
        d = self.call("GET", "/api/pgc/model/list", {"mode": 1})
        return d.get("official_models", []), d.get("default_model") or {}

    def style_tags(self) -> dict:
        """{'genres': [...], 'moods': [...], 'vocals': [...]}"""
        d = self.call("GET", "/api/pgc/prompt/tags/v2")
        return {k: [x.get("tag") for x in v if x.get("tag")]
                for k, v in d.items() if isinstance(v, list)}

    def folders(self) -> list:
        d = self.call("GET", "/api/pgc/folder/list",
                      {"last_id": 0, "size": 30, "require_trash": "true"})
        return d.get("list", [])

    def workspace_id(self) -> int:
        if self._workspace is None:
            ws = [f for f in self.folders() if f.get("type") == 3]
            self._workspace = ws[0]["id"] if ws else 0
        return self._workspace

    def songs(self, folder_id: int | None = None, last_id=0) -> dict:
        """Eine Seite der eigenen Songs: {'list': [feed…], 'last_id', 'more'}.
        Jeder Feed enthält 'songs' (meist zwei Varianten)."""
        return self.call("GET", "/api/pgc/feed/list", {
            "t": 0, "query_type": "mysong", "listRenderType": "mysong",
            "folder_id": folder_id or self.workspace_id(),
            "last_id": last_id or None})

    def song_page(self, folder_id=None, last_id=0) -> tuple[list, int, bool]:
        """Eine Seite Songs flach (neueste zuerst), jeweils mit
        'parent_feed_id' und 'feed_state'. Liefert (songs, nächste last_id,
        weitere vorhanden). Mureka meldet bei voller Seite 'more' auch dann,
        wenn danach nichts mehr kommt — die nächste Seite ist dann leer."""
        d = self.songs(folder_id, last_id) or {}
        out = []
        feeds = d.get("list") or []
        for feed in feeds:
            for s in feed.get("songs") or []:
                s = dict(s)
                s["parent_feed_id"] = feed.get("feed_id")
                s["feed_state"] = feed.get("state")
                out.append(s)
        nxt = d.get("last_id") or 0
        return out, nxt, bool(feeds and d.get("more") and nxt)

    def all_songs(self, folder_id=None, limit_pages=20) -> list:
        """Alle Songs flach (neueste zuerst), jeweils mit 'feed_state'."""
        out, last = [], 0
        for _n in range(limit_pages):
            songs, last, more = self.song_page(folder_id, last)
            out += songs
            if not more:
                break
        return out

    def song_detail(self, song_id: int) -> dict:
        """Song mit Lyrics als Text ('lyrics'), den Abschnitten mit
        Zeitmarken ('lyrics_sections') und dem Style ('prompt')."""
        d = self.call("GET", "/api/pgc/song/detail", {"song_id": song_id}) \
            or {}
        song = dict(d.get("song") or {})
        sections = song.get("lyrics")
        song["lyrics_sections"] = sections if isinstance(sections, list) \
            else []
        song["lyrics"] = lyrics_text(sections)
        song["prompt"] = (d.get("prompt") or {}).get("content", "")
        return song

    # -------------------------------------------------------- KI-Helfer (frei)
    def generate_lyrics(self, idea: str) -> tuple[str, str]:
        """Auto-Lyrics aus einer Idee: (titel, lyrics)."""
        title, lyrics = "", ""
        for ev, d in self.stream("/api/pgc/lyrics-stream/generate", {
                "lyrics": "", "create_title": True, "type": 4,
                "prompt": {"content": idea}}):
            if ev == "title":
                title += d.get("title", "")
            elif ev == "lyrics":
                lyrics += d.get("lyrics", "")
        return title.strip(), lyrics.strip()

    def continue_lyrics(self, lyrics: str, whole=True,
                        title: str | None = None) -> tuple[str, str]:
        """Vorhandene Lyrics fortsetzen: ganz fertigschreiben (whole) oder
        nur die nächste Zeile. Liefert (titel, neuer_teil)."""
        d = self.call("POST", "/api/pgc/lyrics/generate", {
            "lyrics": lyrics, "create_title": not title, "title": title,
            "type": 4 if whole else 1})
        return (d.get("title") or title or ""), d.get("lyrics", "")

    def optimize_lyrics(self, lyrics: str) -> str:
        out = ""
        for ev, d in self.stream("/api/pgc/lyrics-stream/optimize",
                                 {"lyrics": lyrics}):
            if ev == "lyrics":
                out += d.get("lyrics", "")
        return out.strip() or lyrics

    def enhance_style(self, style: str, lyrics: str = "", surprise=False,
                      remix=False) -> str:
        """Style-Prompt von der KI ausbauen ("Match my vibe") oder neu
        interpretieren ("Surprise me")."""
        out = ""
        for ev, d in self.stream("/api/pgc/style-stream/enhance", {
                "prompt": {"content": style}, "lyrics": lyrics or "",
                "mode": "surprise" if surprise else "match",
                "scene": "remix" if remix else "general"}):
            if ev == "style":
                out += d.get("content", "")
        return out.strip() or style

    def lyrics_check(self, lyrics: str) -> dict:
        """Murekas Vorabprüfung: {'optimize_type', 'need_popup_guidance'}."""
        return self.call("POST", "/api/pgc/lyrics/optimize/detect",
                         {"lyrics": lyrics}) or {}

    # ------------------------------------------------- Erzeugen (KOSTET!)
    def generate(self, *, title="", lyrics="", style="", instrumental=False,
                 gender="", model="", refer=None, remix=None, vocal=None,
                 motif=None, folder_id=None) -> dict:
        """Einen Song erzeugen (zwei Varianten). refer/remix/vocal/motif sind
        die Objekte aus use_resource()/remix_song()."""
        fid = folder_id or self.workspace_id()
        if instrumental:
            body = {"prompt": {"content": style or "Randomly generate a song"},
                    "refer": refer, "title": title,
                    "duration_milliseconds": None, "mode": 3,
                    "template_id": None, "folder_id": fid}
            if model:
                body["model"] = model
            if remix:
                body["remix"] = remix
        else:
            body = {"title": title, "lyrics": lyrics, "refer": refer,
                    "vocal": vocal, "motif": motif, "remix": remix,
                    "prompt": {"content": style, "gender": gender or ""},
                    "mode": 0, "parent_song_id": None, "template_id": None,
                    "folder_id": fid}
            if model:
                body["model"] = model
        return self._costly("/api/pgc/feed/generate", body)

    def extend(self, song: dict, start_ms: int, lyrics: str,
               title: str | None = None, folder_id=None) -> dict:
        """Song ab start_ms mit neuen Lyrics verlängern."""
        return self._costly("/api/pgc/feed/regenerate", {
            "parent_song_id": song["song_id"], "type": 2,
            "generation_method": 2, "is_generated_from_uploaded_file": False,
            "start_milliseconds": int(start_ms), "lyrics": lyrics,
            "title": title or song.get("title", ""), "outer_song": None,
            "folder_id": folder_id or self.workspace_id()})

    def cancel(self, feed_id: int):
        return self.call("POST", "/api/pgc/feed/generate/cancel",
                         {"feed_id": feed_id})

    # -------------------------------------------- Remix / Uploads (frei)
    def remix_song(self, song_id: int) -> dict:
        """Remix-Entwurf eines eigenen Songs: {'title','lyrics','prompt',
        'remix'} — 'remix' geht dann an generate(remix=…)."""
        return self.call("POST", "/api/pgc/song/remix", {"song_id": song_id})

    def resources(self) -> list:
        """Eigene hochgeladene Audiodateien."""
        out, last = [], 0
        for _n in range(20):
            d = self.call("GET", "/api/pgc/resource/list/mine",
                          {"last_id": last})
            out += d.get("list", [])
            last = d.get("last_id")
            if not last or not d.get("list"):
                break
        return out

    def upload(self, path: str, control_type=CT_REFERENCE,
               title: str | None = None, progress=None) -> dict:
        """Audiodatei (mp3/wav/m4a) hochladen und als Ressource anmelden."""
        p = Path(path)
        dur = audio_duration_ms(str(p))
        tok = self.call("GET", "/api/misc/cos-token")
        ext = p.suffix.lower() or ".mp3"
        key = tok["allow_prefix"] + str(uuid.uuid4()) + ext
        ctype = mimetypes.guess_type(p.name)[0] or "audio/mpeg"
        data = p.read_bytes()
        date = email.utils.formatdate(usegmt=True)
        sign = "PUT\n\n%s\n%s\nx-oss-security-token:%s\n/%s/%s" % (
            ctype, date, tok["session_token"], tok["bucket"], key)
        sig = base64.b64encode(hmac.new(tok["tmp_secret_key"].encode(),
                                        sign.encode(), hashlib.sha1).digest())
        url = "https://%s.%s/%s" % (tok["bucket"], tok["endpoint"], key)
        if progress:
            progress(0, len(data))
        r = requests.put(url, data=data, timeout=(20, 600), headers={
            "Content-Type": ctype, "Date": date,
            "x-oss-security-token": tok["session_token"],
            "Authorization": "OSS %s:%s" % (tok["tmp_secret_id"],
                                            sig.decode())})
        if r.status_code >= 300:
            raise MurekaError(_("Upload fehlgeschlagen (HTTP %d)")
                              % r.status_code)
        if progress:
            progress(len(data), len(data))
        return self.call("POST", "/api/pgc/resource/save", {
            "url": key, "duration_milliseconds": dur,
            "title": (title or p.stem)[:60], "control_type": control_type,
            "source_type": 2})

    def use_resource(self, control_type: int, *, resource_id=None,
                     song_id=None, start_ms=0, end_ms=None) -> dict:
        """Ausschnitt eines Uploads (oder eigenen Songs) als Reference/Remix/
        Vocal/Melody vorbereiten. Liefert das Objekt für generate() und ggf.
        einen erkannten Style ('prompt'), bei Remix auch erkannte Lyrics."""
        body = {"control_type": control_type, "trim_start_ms": int(start_ms),
                "trim_end_ms": int(end_ms)}
        if resource_id:
            body["resource_id"] = resource_id
        if song_id:
            body["song_id"] = song_id
        d = self.call("POST", "/api/pgc/resource/use", body, 180)
        key = {CT_REFERENCE: "refer", CT_REMIX: "remix", CT_VOCAL: "vocal",
               CT_MELODY: "motif"}.get(control_type)
        obj = dict(d.get(key) or {})
        if control_type == CT_REFERENCE and obj:
            obj.update({"prompt": d.get("prompt"), "song_id": song_id,
                        "resource_id": resource_id,
                        "trim_start_ms": int(start_ms),
                        "trim_end_ms": int(end_ms), "type": "refer"})
        return {"object": obj, "prompt": (d.get("prompt") or {}).get(
            "content", ""), "raw": d}

    def delete_resource(self, resource_id: int):
        return self.call("POST", "/api/pgc/resource/delete",
                         {"id": resource_id})

    def rename_resource(self, resource_id: int, title: str):
        return self.call("POST", "/api/pgc/resource/rename",
                         {"id": resource_id, "title": title})

    # --------------------------------------------- Songs verwalten (frei)
    def download_mp3(self, song: dict, target_dir: str, progress=None,
                     out: str | None = None) -> str:
        """MP3 nach out laden (oder nach target_dir/<Titel> - <id>.mp3)."""
        d = self.call("POST", "/api/pgc/song/download",
                      {"song_id": song["song_id"], "t": 1})
        url = cdn_url(d["oss_key"])
        if not out:
            out = os.path.join(target_dir, "%s - %s.mp3" % (
                safe_filename(song.get("title")), song["song_id"]))
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with requests.get(url, stream=True, timeout=(20, 300)) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length") or 0)
            got = 0
            with open(out + ".part", "wb") as f:
                for chunk in r.iter_content(256 * 1024):
                    f.write(chunk)
                    got += len(chunk)
                    if progress:
                        progress(got, total)
        os.replace(out + ".part", out)
        return out

    def rename_song(self, song: dict, title: str):
        cover = (song.get("cover") or "").split("?")[0]
        return self.call("POST", "/api/pgc/song/modify", {
            "song_id": song["song_id"], "title": title, "cover": cover})

    def trash_song(self, song_id: int):
        return self.call("POST", "/api/pgc/folder/trash/move",
                         {"assets": [{"asset_type": 1, "asset_id": song_id}]})

    def restore_song(self, song_id: int):
        return self.call("POST", "/api/pgc/folder/trash/restore",
                         {"assets": [{"asset_type": 1, "asset_id": song_id}]})

    def like_song(self, song_id: int, like=True):
        return self.call("POST", "/api/pgc/user/song/favorite",
                         {"song_id": song_id, "state": 1 if like else 0})
