# CLAUDE.md — murekapp

wxPython-Oberfläche für den KI-Musikdienst **Mureka** (mureka.ai). murekapp
hackt nichts: es steuert einen echten Chrome und ruft dort dieselben
Web-Aufrufe auf, die Murekas Website beim Klicken macht.

## Aufbau

```
murekapp/
  chrome_install.py  Chrome for Testing laden (~/.murekapp/browser/<version>)
  cdp.py             DevTools-Protokoll (WebSocket + Lesethread)
  browser.py         Chrome starten (kopflos / sichtbar zum Login), Mureka-Tab
  api.py             alle Mureka-Funktionen (fetch im Tab) + OSS-Upload
  settings.py        ~/.murekapp/settings.json
  gui/               main_frame (Start, Login, Polling), create_panel,
                     library_panel, uploads_panel, dialogs, worker
docs/API.md          Murekas Endpunkte und Felder (mitgeschnitten)
```

Start: `./run.sh` bzw. `python3 -m murekapp`.

Bauen (macOS): `./compile.sh` → `dist/murekapp.app` (PyInstaller, `murekapp.spec`,
Einstieg `murekapp_launcher.py`); `--dmg` zusätzlich Disk-Image; `--release`
signiert + notarisiert (Zugangsdaten `compile.sh.dat` hier oder
`../klango/compile.sh.dat`). Vor dem Signieren läuft `murekapp --selftest`
gegen das gebaute Paket (nur Importe/Abhängigkeiten, kein Fenster/Netz/Ton) —
neue Module dort in `selftest()` eintragen. Chrome for Testing wird nicht
mitgepackt, sondern beim ersten Start geladen.

Bauen (Windows): `compile.cmd` (`zip` → `murekapp-<version>-win64.zip`,
--onedir). Auf der Windows-Testmaschine (globale CLAUDE.md) unter
`C:\Users\felix\build\murekapp` mit venv: `set PYTHON=venv\Scripts\python.exe`.
Dort gibt es keinen SingletonLock-Symlink; `browser._win_locked()` prüft
`<profil>\lockfile`.

Release-CI: `.github/workflows/release.yml` baut mit denselben Skripten
macOS (arm64 + x86_64) und Windows. Tag `v<__version__>` pushen → GitHub-
Release mit DMGs und ZIP; „Run workflow“ baut nur. Signieren/Notarisieren
in der CI nur, wenn die Apple-Secrets im Repo gesetzt sind (Liste im
Workflow-Kopf), sonst unsigniert.

## Regeln

- **Chrome for Testing**, nicht Playwright-Chromium, nicht headless-shell
  (Vorbild: `~/Documents/projekte/klango/klango4/src/klango4/net/webengine.py`).
  Normal kopflos; nur zur Anmeldung sichtbar. Chrome immer über
  `Browser.close` beenden, sonst gehen frische Cookies verloren.
  Reißt die Verbindung ab (Chrome abgestürzt, WebSocket weg), startet
  `Browser.eval()` Chrome im selben `Browser`-Objekt neu und wiederholt den
  Aufruf — kostenpflichtige Aufrufe laufen mit `retry=False` und werden nie
  automatisch wiederholt. Der sichtbare Login-Chrome startet nicht neu.
- **Credits schonen.** Kostenpflichtig sind nur `feed/generate` und
  `feed/regenerate` (siehe docs/API.md). Tests immer mit `MUREKAPP_DRYRUN=1`
  — dann landen diese Aufrufe nur in `Mureka.dry_log`. Vor jedem echten
  Auftrag zeigt der Erstellen-Knopf den Preis; eine Rückfrage gibt es nur,
  wenn sie im Menü Datei eingeschaltet ist (Standard: aus, Nutzerwunsch).
- **Barrierefreiheit:** nur native wx-Steuerelemente (ListBox statt
  ListCtrl-Report, das auf macOS generisch gezeichnet wird), jedes mit
  Beschriftung und `SetName`, Tastenkürzel (&), Enter/Entf/F2/F5 in Listen.
  **macOS:** wxOSX macht aus „&x“ auf Knöpfen Befehl-X (schluckte
  Befehl-V/C/A, Befehl-E hätte Songs erzeugt) → `dialogs.plain()` /
  `plain_buttons()` entfernen die & dort; neue Knöpfe/Dialoge damit
  behandeln. Kein `SetDefault()` auf kostenpflichtigen Knöpfen (Enter im
  Titelfeld hätte einen Auftrag gestartet). `wx.FileDialog` nur mit
  zwei+ Filtern (`dialogs.MP3_FILES`/`AUDIO_FILES`), sonst Assertion beim
  Bestätigen (wxPython 4.2.5/macOS) und es passiert nichts. VoiceOver liest die
  Statusleiste nicht vor: `MainFrame.status()` sagt Meldungen zusätzlich
  an (`announce.py`); Fortschritt mit `speak=False`.
- **Zweisprachig (Deutsch/Englisch):** jeder sichtbare Text auf Deutsch mit
  `_()` aus `i18n.py` markieren und die englische Fassung in `lang_en.py`
  eintragen (Schlüssel = deutscher Text samt `&` und `%s`). Prüfen:
  `python3 -m murekapp.i18n --check`. Keine Logik, die übersetzte Texte
  zerlegt (außer dem „ – “ in `KINDS`). Sprache: Datei → Sprache /
  Language (auto = Systemsprache), gilt ab dem nächsten Start.
- **Selbsttests spielen keinen Ton ab.** Kopfloser Chrome läuft mit
  `--mute-audio`; „Abspielen“ öffnet den System-Player — in Tests nicht
  auslösen.
- Neue Mureka-Funktionen: erst im sichtbaren Chrome mitschneiden (CDP
  `Network`/`Fetch`; kostenpflichtige Aufrufe mit `Fetch.failRequest`
  abfangen statt senden), dann in api.py + docs/API.md eintragen.
