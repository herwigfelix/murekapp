# murekapp

An accessible desktop app for [Mureka](https://www.mureka.ai), the AI music
generation service. Write lyrics, describe a style, create songs, and manage
your library and uploads — with native controls that work with screen
readers and the keyboard. Available for macOS and Windows, in English and
German.

## Why I built this

I used to be a Suno user. Over time, Suno became more and more restrictive,
and those restrictions kept getting in the way of my creativity, so I
switched to Mureka. There was just one problem: Mureka's website has glaring
accessibility issues.

So I built murekapp. It gives me everything I need from Mureka in a native
desktop app with real, labeled controls, keyboard shortcuts and spoken
status messages — so I can focus on making music instead of fighting the
interface.

## What it does

- **Create songs** with vocals or as instrumentals: title, lyrics, style,
  voice and model. The *Create song* button always shows the price in
  credits before you press it.
- **Lyrics helpers:** generate lyrics from an idea, finish them, add the next
  line, or optimize them.
- **Style helpers:** pick style tags (genres, moods, vocals) or let Mureka's
  *Enhance* improve or reinterpret your style text.
- **Audio sources:** use an upload or one of your own songs as *Reference*,
  *Remix*, *Vocal* or *Melody*, with a selectable clip range.
- **Library:** search, play, download as MP3, extend, remix, rename, create a
  similar song, or move songs to the trash. murekapp checks back by itself
  while songs are being generated and tells you when they are done.
- **Uploads:** upload MP3, WAV or M4A files, rename, delete, and use them as
  audio sources.

## How it works

murekapp does not hack or scrape anything. It runs a real, hidden
[Chrome for Testing](https://developer.chrome.com/blog/chrome-for-testing)
browser and makes the same web requests that Mureka's website makes when you
click its buttons — with your own login. If the connection to that browser is
lost, murekapp restarts it by itself.

Only *Create song* and *Extend* use credits; everything else is free. If you
like, *File → Ask before using credits* adds a confirmation before every paid
request.

## Accessibility

- Only native controls (no custom-drawn lists), each with a label and an
  accessible name.
- Important status messages are announced by VoiceOver on macOS, since it
  does not read the status bar by itself.
- Everything is reachable from the keyboard:

| Key | Action |
| --- | --- |
| Ctrl+1 / Ctrl+2 / Ctrl+3 (Cmd on macOS) | Create, Library, Uploads |
| F5 | Refresh |
| Ctrl+L (Cmd+L) | Load more songs |
| Ctrl+Shift+O (Cmd+Shift+O) | Open the download folder |
| Enter (in the song list) | Play |
| Enter (in the upload list) | Use as audio source |
| Delete | Move song to trash / delete upload |
| F2 | Rename |

## Language

murekapp follows your system language: German on a German system, English
everywhere else. You can choose a language under
*File → Sprache / Language*; the change takes effect the next time you start
the app.

## Installation

Download the latest version from
[Releases](https://github.com/herwigfelix/murekapp/releases):

- **macOS** (11 or later): `murekapp-<version>-mac-arm64.dmg` for Apple
  Silicon, `murekapp-<version>-mac-x86_64.dmg` for Intel Macs. Open the disk
  image and drag murekapp into *Applications*.
- **Windows** (64-bit): unpack `murekapp-<version>-win64.zip` and start
  `murekapp.exe`.

On the first start, murekapp downloads Chrome for Testing once (about
185 MB) and opens it visibly so you can log in to Mureka. After that, the
browser runs invisibly in the background and you stay logged in.

## Running from source

Requires Python 3 (tested with 3.13).

```sh
python3 -m pip install -r requirements.txt
./run.sh            # or: python3 -m murekapp
```

## Building

- **macOS:** `./compile.sh` builds `dist/murekapp.app` and runs a self-test;
  `--dmg` also creates a disk image, `--release` signs and notarizes it
  (credentials in `compile.sh.dat`, which is not part of the repository).
- **Windows:** `compile.cmd zip` builds `murekapp-<version>-win64.zip`.
- **Releases:** pushing a tag `v<version>` (matching `__version__` in
  `murekapp/__init__.py`) makes GitHub Actions build, test, sign and
  notarize all packages and publish them as a release.

Developer notes on Mureka's endpoints are in [docs/API.md](docs/API.md).
Translations live in `murekapp/lang_en.py`; check them with
`python3 -m murekapp.i18n --check`.

## Disclaimer

murekapp is an independent project and is not affiliated with or endorsed
by Mureka. You need your own Mureka account; Mureka's terms of service
apply to everything you create with it.
