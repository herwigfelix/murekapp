# Murekas Web-API (Stand 2026-10-27, Website-Version 1.6.8)

Herausgefunden durch Mitschneiden der echten Website im eingeloggten Chrome.
Alle Pfade relativ zu `https://www.mureka.ai`. murekapp ruft sie per `fetch()`
**im Mureka-Tab** auf (Cookies der Anmeldung, `credentials: include`).

## Allgemein

- Antworten: `{"code": 0, "msg": "OK", "data": …}` — `code != 0` ist ein Fehler.
- Jede Anfrage trägt `time` (ms) — bei GET als Query, bei POST im JSON-Body.
- Kopfzeilen der Website: `X-App-Name: Mureka`, `X-User-Agent`
  (`en/1.6.8/web/android/web/<device_id>/unknown//3x`), `X-Auth-Timestamp`,
  `X-Source`, `X-Firebase-Id`. Keine Signatur — murekapp schneidet sie über
  einen XHR-Hook aus den Anfragen der Seite mit (`browser.HEADER_HOOK`).
- Anmeldung: Cookie `skm_session` (JWT, 30 Tage); die Seite erneuert ihn
  selbst, solange sie geladen ist.
- Dateien: `https://static-cos.mureka.ai/<key>` (öffentlich, z. B. `mp3_url`,
  `cover`).

## Kosten

Nur diese kosten Credits. `model/list` → `required_credits` ist der Preis **pro Song**
(„{credit} gold per song“); jeder Auftrag erzeugt **zwei** Songs, kostet also das
Doppelte. Gemessen am 2026-10-27: Instrumental mit V7.6 (`required_credits` 10)
→ 810 → 790 Credits, abgebucht sofort beim Absenden.

Die Preise ändert Mureka ohne Ankündigung, deshalb liest murekapp sie bei
jedem Start neu und nie fest verdrahtet. Stand 2026-10-27: V9.5 12, V7.6 10,
O2 20. Stand 2026-11-01: V9.5 15, V9 15, V8 12, O2 20, V7.6 10,
V7.5-all 10 (je Song).

| Endpunkt | Zweck |
|---|---|
| `POST /api/pgc/feed/generate` | Song erzeugen (auch Remix/Reference/Vocal/Melody) |
| `POST /api/pgc/feed/regenerate` | Extend, Abschnitt neu erzeugen |
| `POST /api/pgc/song/trim`, `song/cover-voice`, `song/separate`, Video… | (in murekapp noch nicht) |

Kostenlos: Lyrics (generieren/fortsetzen/optimieren), Style-Enhance,
Uploads, `resource/use`, `song/remix` (nur Entwurf), Download MP3, Bibliothek.
WAV/Stems/MIDI/Studio sind nur mit „Premier“-Abo freigeschaltet.

## Erzeugen

`POST /api/pgc/feed/generate`

Mit Gesang (`mode: 0`):
```json
{"title": "…", "lyrics": "[Verse]\n…", "refer": null, "vocal": null,
 "motif": null, "remix": null,
 "prompt": {"content": "<Style>", "gender": "" | "female" | "male"},
 "mode": 0, "parent_song_id": null, "template_id": null,
 "model": "mureka-9.5", "folder_id": <Workspace-ID>}
```
Instrumental (`mode: 3`): `{"prompt": {"content": "<Style>"}, "refer": …,
"title", "duration_milliseconds": null, "mode": 3, "template_id": null,
"model", "folder_id"}` — ohne Style schickt die Seite `"Randomly generate a song"`.

Grenzen: Titel 50, Lyrics 5000, Style 1000 Zeichen. Vorher fragt die Seite
`POST /api/pgc/lyrics/optimize/detect {"lyrics"}` → `{optimize_type,
need_popup_guidance}` (bietet dann „Lyrics optimieren“ an).

Antwort (echter Lauf): `{"conn_id": "…", "feed": {"feed_id", "state": 2,
"wait_num", "is_accelerated", "generation_method", "model": "V7.6", "mode"}}`.
Beide Songs waren nach ~60 s fertig (`generate_state` 2 → 3).
Achtung: jeder Song in `feed/list` hat ein EIGENES `feed_id`-Feld, das nicht
dem `feed_id` des Auftrags entspricht.

Fortschritt: SSE `GET /api/sse/subscribe?conn_id=…` (Ereignis `done`), oder
einfach `feed/list` abfragen. `generate_state` je Song: 1/2 läuft, 3 fertig,
4/6/10/11 fehlgeschlagen.

## Extend

`POST /api/pgc/feed/regenerate`
```json
{"parent_song_id": <song_id>, "type": 2, "generation_method": 2,
 "is_generated_from_uploaded_file": false, "start_milliseconds": <ab hier>,
 "lyrics": "<neue Lyrics, max 3000>", "title": "…", "outer_song": null,
 "folder_id": <Workspace-ID>}
```
Die Website bietet „Extend“ nicht für jeden Song an (bei V9.5-Songs fehlte es).

## Remix

1. `POST /api/pgc/song/remix {"song_id"}` → Entwurf `{title, lyrics, prompt,
   remix: {id, url, duration_milliseconds, title, source_type, lyrics, …}}`
2. `feed/generate` mit `"remix": {…remix, "prompt": {"content": style}}`.

## Uploads & Audio-Vorlagen

Upload: `GET /api/misc/cos-token` → Aliyun-OSS-STS (`tmp_secret_id`,
`tmp_secret_key`, `session_token`, `bucket`, `endpoint`, `allow_prefix`) →
`PUT https://<bucket>.<endpoint>/<allow_prefix><uuid>.mp3` (OSS-V1-Signatur) →
`POST /api/pgc/resource/save {"url": key, "duration_milliseconds", "title",
"control_type", "source_type": 2}` → `{id, …}`.

Liste: `GET /api/pgc/resource/list/mine?last_id=0`; löschen
`POST resource/delete {"id"}`; umbenennen `resource/rename`.

Verwenden: `POST /api/pgc/resource/use {"control_type", "trim_start_ms",
"trim_end_ms", "resource_id" | "song_id"}` → je nach Typ `refer`/`remix`/
`vocal`/`motif`-Objekt (+ erkannter Style in `prompt`, bei Remix erkannte
Lyrics).

| control_type | Bedeutung | Länge |
|---|---|---|
| 1 | Reference (Stil) | ≤ 30 s |
| 2 | Melody (motif) | ? |
| 3 | Vocal | ? |
| 11 | Remix eines Uploads | 10–480 s (`remix/config`) |

Fürs Reference-`refer` ergänzt die Seite `prompt, song_id, resource_id,
trim_start_ms, trim_end_ms, type: "refer"`.

## KI-Helfer (SSE, kostenlos)

Antwort `text/event-stream`, Blöcke `event:<name>` / `data:<json>`, Ende
`event:done`, Fehler `event:error` (`{code, msg}`).

- `POST /api/pgc/lyrics-stream/generate {"lyrics": "", "create_title": true,
  "type": 4, "prompt": {"content": "<Idee, max 200>"}}` → `title`, `lyrics`
- `POST /api/pgc/lyrics-stream/optimize {"lyrics"}` → `lyrics`
- `POST /api/pgc/style-stream/enhance {"prompt": {"content"}, "lyrics",
  "mode": "match" | "surprise", "scene": "general" | "remix"}` → `style`
  (`{"content"}`)
- nicht-streamend: `POST /api/pgc/lyrics/generate {"lyrics", "create_title",
  "title", "type": 4 (fertigschreiben) | 1 (nächste Zeile), "song_id"?}`
  → `{title, lyrics}`

## Bibliothek

- Ordner: `GET /api/pgc/folder/list?last_id=0&size=30&require_trash=true`
  (`type 3` = Workspace, `type 2` = Papierkorb)
- Songs: `GET /api/pgc/feed/list?t=0&query_type=mysong&listRenderType=mysong
  &folder_id=…&last_id=…` → `{list: [feed{feed_id, state, songs[…]}],
  last_id, more}` — 20 Feeds (≈40 Songs) je Seite; `more` ist bei voller
  Seite auch dann `true`, wenn danach nichts mehr kommt (nächste Seite: `{}`).
  murekapp lädt erst eine Seite, weitere über „Weitere Songs laden“.
- Details: `GET /api/pgc/song/detail?song_id=…` → `{song{…, lyrics: [Abschnitt{
  user_input_tag, start, end, rows[{start, end, text}]}]}, prompt{content}, …}`
  — Lyrics also als Abschnitte mit Zeitmarken (ms), nicht als Text.
- MP3: `POST /api/pgc/song/download {"song_id", "t": 1}` → `{oss_key}`
- Papierkorb: `POST /api/pgc/folder/trash/move {"assets": [{"asset_type": 1,
  "asset_id": song_id}]}`, zurück: `folder/trash/restore`
- Verschieben: `folder/assets/move {"assets", "folder_id"}`
- Titel/Cover: `POST /api/pgc/song/modify {"song_id", "title", "cover"}`
- Like: `POST /api/pgc/user/song/favorite {"song_id", "state"}`

## Sonstiges

- `GET /api/pgc/profile` → `{user{stage_name, vip_name…}, credits}`
- `GET /api/pgc/model/list?mode=1` → `official_models`, `default_model`
- `GET /api/pgc/prompt/tags/v2` → `genres`, `moods`, `vocals`
- Song-Editor (Abschnitte neu erzeugen): Seite `/song-edit/<song_id>`, schickt
  ebenfalls `feed/regenerate` (andere `type`-Werte, noch nicht kartiert).
- Volle Endpunktliste aus Murekas JavaScript (Methode, Pfad, Funktionsname): `docs/endpoints.txt`.
