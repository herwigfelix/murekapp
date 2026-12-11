# lang_en.py — englische Texte für murekapp (siehe i18n.py).
#
# Schlüssel = deutscher Text genau wie im Code (mit &-Kürzel, %-Platzhaltern,
# \t-Tastenkürzel). Fehlt ein Eintrag, erscheint der deutsche Text.
# Prüfen: python3 -m murekapp.i18n --check
#
# &-Kürzel innerhalb eines Fensters möglichst eindeutig halten (Alt-Tasten
# unter Windows; auf dem Mac entfernt dialogs.plain() sie von Knöpfen).

EN = {
    # ------------------------------------------------------------- Fehler
    "Fehler": "Error",
    "Fehler %s": "Error %s",
    "Audiodatei nicht lesbar: %s": "Cannot read audio file: %s",
    "Unerwartete Antwort von %s": "Unexpected response from %s",
    "Upload fehlgeschlagen (HTTP %d)": "Upload failed (HTTP %d)",
    "Ein anderer Chrome benutzt das murekapp-Profil noch (%s). Bitte "
    "schließen.":
        "Another Chrome is still using the murekapp profile (%s). Please "
        "close it.",
    "Chrome for Testing ist nicht installiert":
        "Chrome for Testing is not installed",
    "JavaScript-Fehler": "JavaScript error",
    "Chrome hat sich sofort beendet (läuft er schon mit diesem Profil?)":
        "Chrome quit immediately (is it already running with this "
        "profile?)",
    "Chrome antwortet nicht": "Chrome is not responding",
    "Browser wurde beendet": "The browser was shut down",
    "Die Browser-Verbindung brach während des Aufrufs ab. Sie ist "
    "wiederhergestellt, aber ob der Auftrag Mureka noch erreicht hat, ist "
    "unklar — bitte erst in der Bibliothek nachsehen (F5), bevor du es "
    "erneut versuchst.":
        "The browser connection dropped during the request. It has been "
        "restored, but it is unclear whether the request still reached "
        "Mureka — please check the library first (F5) before you try "
        "again.",
    "Browser-Verbindung getrennt, Neustart fehlgeschlagen: %s":
        "Browser connection lost, restart failed: %s",
    "Browser-Verbindung getrennt": "Browser connection lost",
    "Zeitüberschreitung bei %s": "Timeout during %s",
    "Diese Plattform wird nicht unterstützt":
        "This platform is not supported",
    "Das Paket enthält keinen Browser":
        "The package does not contain a browser",

    # ------------------------------------------------------ Seite Erstellen
    "Art des Songs": "Song type",
    "Mit &Gesang": "With &vocals",
    "&Instrumental": "&Instrumental",
    "&Titel (max. 50 Zeichen):": "&Title (max. 50 characters):",
    "&Lyrics (max. 5000 Zeichen, leer = KI schreibt sie beim Erstellen):":
        "&Lyrics (max. 5000 characters, empty = AI writes them when "
        "creating):",
    "Lyrics aus &Idee erzeugen …": "Lyrics from i&dea …",
    "Lyrics &fertigschreiben": "&Finish lyrics",
    "&Nächste Zeile": "&Next line",
    "Lyrics &optimieren": "&Optimize lyrics",
    "&Style – Genre, Stimmung, Instrumente (max. 1000 Zeichen):":
        "&Style – genre, mood, instruments (max. 1000 characters):",
    "Style-&Tags …": "Style t&ags …",
    "Enhance: &verbessern": "Enhance: im&prove",
    "Enhance: über&raschen": "Enhance: s&urprise me",
    "Automatisch": "Automatic",
    "Weiblich": "Female",
    "Männlich": "Male",
    "St&imme:": "Voi&ce:",
    "&Modell:": "&Model:",
    "Audio-Vorlage (optional)": "Audio source (optional)",
    "Art der Vorlage": "Source type",
    "Vorlage &wählen …": "C&hoose source …",
    "Vorlage &entfernen": "&Remove source",
    "Keine Vorlage gewählt.": "No source chosen.",
    "Song &erstellen": "Cr&eate song",
    "Song &erstellen (%d Credits)": "Cr&eate song (%d credits)",
    "%s – %d Credits pro Auftrag (2 Songs) – %s":
        "%s – %d credits per request (2 songs) – %s",
    "KI arbeitet …": "AI is working …",
    "Worum soll das Lied gehen? (Thema, Geschichte, Stimmung — max. 200 "
    "Zeichen)":
        "What should the song be about? (topic, story, mood — max. 200 "
        "characters)",
    "Lyrics aus Idee erzeugen": "Lyrics from idea",
    "Die vorhandenen Lyrics werden ersetzt. Fortfahren?":
        "The existing lyrics will be replaced. Continue?",
    "Lyrics ersetzen": "Replace lyrics",
    "KI schreibt Lyrics …": "AI is writing lyrics …",
    "Lyrics erzeugt: %s": "Lyrics created: %s",
    "KI schreibt …": "AI is writing …",
    "Erst Lyrics eingeben.": "Enter some lyrics first.",
    "Nichts zu optimieren": "Nothing to optimize",
    "KI optimiert …": "AI is optimizing …",
    "Lyrics optimiert.": "Lyrics optimized.",
    "Die Tag-Liste ist noch nicht geladen.":
        "The tag list has not been loaded yet.",
    "KI verbessert …": "AI is improving …",
    "Style verbessert.": "Style improved.",
    "%s: %s (%d Sekunden)": "%s: %s (%d seconds)",
    "Bitte Lyrics oder einen Style eingeben (oder „Instrumental“ wählen).":
        "Please enter lyrics or a style (or choose “Instrumental”).",
    "Zu wenig Angaben": "Not enough information",
    "Ein Instrumental-Auftrag mit %s (2 Songs à %d Credits)":
        "An instrumental request with %s (2 songs at %d credits each)",
    "Ein Gesangs-Auftrag mit %s (2 Songs à %d Credits)":
        "A vocal request with %s (2 songs at %d credits each)",
    "Auftrag wird gesendet …": "Sending request …",
    "Trockenlauf: nichts gesendet.": "Dry run: nothing sent.",
    "Auftrag gesendet (%d Credits) – Fortschritt in der Bibliothek.":
        "Request sent (%d credits) – see the library for progress.",
    "Erstellen fehlgeschlagen": "Creating failed",

    # ------------------------------------------------------------- Dialoge
    "MP3-Dateien (*.mp3)|*.mp3|Alle Dateien (*.*)|*.*":
        "MP3 files (*.mp3)|*.mp3|All files (*.*)|*.*",
    "Audio (*.mp3;*.wav;*.m4a)|*.mp3;*.wav;*.m4a|Alle Dateien (*.*)|*.*":
        "Audio (*.mp3;*.wav;*.m4a)|*.mp3;*.wav;*.m4a|All files (*.*)|*.*",
    "%s kostet %d Credits.\nDein Guthaben: %s Credits.\n\nWirklich "
    "starten?":
        "%s costs %d credits.\nYour balance: %s credits.\n\nReally start?",
    "Credits werden verbraucht": "Credits will be used",
    "&Starten": "&Start",
    "&Abbrechen": "&Cancel",
    "Style-Tags auswählen": "Choose style tags",
    "Genres": "Genres",
    "Stimmungen": "Moods",
    "Gesang": "Vocals",
    "Leertaste kreuzt an. Die Tags werden an den Style-Text angehängt.":
        "Space checks an item. The tags are appended to the style text.",
    "Reference – Stil eines Stücks übernehmen":
        "Reference – adopt the style of a track",
    "Remix – Melodie behalten, neu interpretieren":
        "Remix – keep the melody, reinterpret it",
    "Vocal – Stimme übernehmen": "Vocal – adopt the voice",
    "Melody – Melodie-Idee übernehmen": "Melody – adopt a melody idea",
    "Audio-Vorlage: ": "Audio source: ",
    "Quelle": "Source",
    "Hochgeladene Datei": "Uploaded file",
    "Eigener Song": "Own song",
    "Neue Datei hochladen": "Upload new file",
    "&Auswahl:": "&Selection:",
    "Ausschnitt &Start (Sekunden):": "Clip s&tart (seconds):",
    "Ausschnitt &Ende (Sekunden):": "Clip &end (seconds):",
    "Länge des Ausschnitts: %d bis %d Sekunden.":
        "Clip length: %d to %d seconds.",
    "Audiodatei wählen": "Choose audio file",
    "ohne Titel": "untitled",
    "Ausschnitt passt nicht": "Clip does not fit",
    "Bitte erst etwas auswählen.": "Please select something first.",
    " – wird vorbereitet …": " – preparing …",
    "Song verlängern: %s": "Extend song: %s",
    "Länge des Songs: %s. Murekas Extend unterstützt Englisch, Spanisch, "
    "Portugiesisch, Chinesisch, Japanisch und Koreanisch am besten.":
        "Song length: %s. Mureka's Extend works best with English, "
        "Spanish, Portuguese, Chinese, Japanese and Korean.",
    "Verlängern ab &Sekunde:": "Extend from &second:",
    "&Lyrics für die Verlängerung (max. 3000 Zeichen):":
        "&Lyrics for the extension (max. 3000 characters):",
    "Lyrics von der &KI schreiben lassen": "Let the &AI write lyrics",
    "&Verlängern": "E&xtend",

    # ----------------------------------------------------- Seite Bibliothek
    "wird erzeugt": "generating",
    "fertig": "done",
    "fehlgeschlagen": "failed",
    "Status %s": "Status %s",
    "Benutzerordner": "Home folder",
    "&Suchen (Titel oder Style):": "Se&arch (title or style):",
    "&Songs:": "&Songs:",
    "Weitere Songs &laden": "Load &more songs",
    "Weitere Songs laden": "Load more songs",
    "&Details:": "Detai&ls:",
    "&Abspielen": "&Play",
    "&Herunterladen (MP3)": "&Download (MP3)",
    "&Verlängern …": "E&xtend …",
    "&Remix …": "&Remix …",
    "Als Re&ference nutzen": "Use as re&ference",
    "Ähnlichen Song &erstellen": "Create s&imilar song",
    "&Umbenennen …": "Re&name …",
    "In den &Papierkorb": "Move to &trash",
    "Aktualisieren (F5)": "Refresh (F5)",
    "(keine Songs)": "(no songs)",
    "Bitte erst einen Song auswählen.": "Please select a song first.",
    "Dieser Song ist noch nicht fertig.": "This song is not finished yet.",
    "Titel: %s": "Title: %s",
    "Länge: %s": "Length: %s",
    "Modell: %s": "Model: %s",
    "Style: %s": "Style: %s",
    "Genres: %s": "Genres: %s",
    "Stimmung: %s": "Mood: %s",
    "Tempo: %s BPM": "Tempo: %s BPM",
    "Lyrics:": "Lyrics:",
    "(Lyrics werden geladen …)": "(loading lyrics …)",
    "Abspielen": "Play",
    "Herunterladen (MP3)": "Download (MP3)",
    "Verlängern …": "Extend …",
    "Remix …": "Remix …",
    "Als Reference nutzen": "Use as reference",
    "Ähnlichen Song erstellen": "Create similar song",
    "Umbenennen …": "Rename …",
    "In den Papierkorb": "Move to trash",
    "Wird im Standard-Player abgespielt.":
        "Playing in the default player.",
    "Laden": "Loading",
    "Song speichern unter": "Save song as",
    "Gespeichert: %s im Ordner %s.": "Saved: %s in the folder %s.",
    "Herunterladen": "Downloading",
    "Verlängern von „%s“ (voraussichtlich 2 Songs)":
        "Extending “%s” (probably 2 songs)",
    "Verlängerung wird gesendet …": "Sending extension …",
    "Verlängerung gesendet (ca. %d Credits) – Fortschritt in der "
    "Bibliothek.":
        "Extension sent (about %d credits) – see the library for "
        "progress.",
    "Verlängern fehlgeschlagen": "Extending failed",
    "Für diesen Song ist Remix nicht erlaubt.":
        "Remix is not allowed for this song.",
    "Remix wird vorbereitet …": "Preparing remix …",
    "Remix vorbereitet – Lyrics und Style anpassen, dann „Song erstellen“.":
        "Remix prepared – adjust lyrics and style, then “Create song”.",
    "Remix nicht möglich": "Remix not possible",
    "Neuer Titel (max. 50 Zeichen):": "New title (max. 50 characters):",
    "Song umbenennen": "Rename song",
    "„%s“ in den Papierkorb legen?": "Move “%s” to the trash?",
    "Papierkorb": "Trash",

    # ------------------------------------------------------- Seite Uploads
    "&Hochgeladene Audiodateien:": "&Uploaded audio files:",
    "Datei &hochladen …": "Upload &file …",
    "Verwenden als …": "Use as …",
    "&Löschen": "&Delete",
    "Aktualisieren": "Refresh",
    "Erlaubt sind MP3, WAV und M4A. Mit dem Hochladen akzeptierst du "
    "Murekas Hinweise zu Uploads.":
        "MP3, WAV and M4A are allowed. By uploading you accept Mureka's "
        "notes on uploads.",
    "(noch nichts hochgeladen)": "(nothing uploaded yet)",
    "Bitte erst eine Datei auswählen.": "Please select a file first.",
    "Audiodatei hochladen": "Upload audio file",
    "Lade hoch: %s …": "Uploading: %s …",
    "Hochgeladen: %s": "Uploaded: %s",
    "Upload fehlgeschlagen": "Upload failed",
    "Wofür soll „%s“ verwendet werden?": "What should “%s” be used for?",
    "Verwenden als": "Use as",
    "Neuer Name:": "New name:",
    "Umbenennen": "Rename",
    "„%s“ bei Mureka löschen?": "Delete “%s” from Mureka?",
    "Löschen": "Delete",

    # --------------------------------------------------------- Hauptfenster
    "Bei Mureka anmelden": "Log in to Mureka",
    "Chrome wird jetzt sichtbar geöffnet.\n\nBitte melde dich dort bei "
    "Mureka an — z. B. über „Sign in“ oder indem du einmal auf „Create“ "
    "klickst, dann erscheint die Anmeldung.\n\nSobald die Anmeldung "
    "erkannt ist, schließt sich Chrome und murekapp läuft unsichtbar im "
    "Hintergrund weiter. Das ist nur einmal nötig.":
        "Chrome will now open visibly.\n\nPlease log in to Mureka there — "
        "e.g. via “Sign in”, or click “Create” once and the login will "
        "appear.\n\nAs soon as the login is detected, Chrome closes and "
        "murekapp keeps running invisibly in the background. You only "
        "need to do this once.",
    "Chrome startet …": "Starting Chrome …",
    "Abbrechen": "Cancel",
    "Warte auf Anmeldung …": "Waiting for login …",
    "Chrome ließ sich nicht starten": "Chrome could not be started",
    "Angemeldet!": "Logged in!",
    "Erstellen": "Create",
    "Bibliothek": "Library",
    "Uploads": "Uploads",
    "Starte …": "Starting …",
    "&Datei": "&File",
    "&Ansicht": "&View",
    "Neu &anmelden …": "Log &in again …",
    "Download-Ordner ö&ffnen\tCtrl+Shift+O":
        "O&pen download folder\tCtrl+Shift+O",
    "Standard-&Download-Ordner wählen …": "Choose default &download folder …",
    "Vor Credit-Verbrauch &nachfragen": "As&k before using credits",
    "Automatisch (Systemsprache)": "Automatic (system language)",
    "&Beenden\tCtrl+Q": "&Quit\tCtrl+Q",
    "&Erstellen": "&Create",
    "&Bibliothek": "&Library",
    "&Uploads": "&Uploads",
    "&Aktualisieren\tF5": "&Refresh\tF5",
    "&Weitere Songs laden\tCtrl+L": "Load &more songs\tCtrl+L",
    "%s Credits": "%s credits",
    "murekapp braucht einmalig „Chrome for Testing“ (ca. 185 MB). Jetzt "
    "herunterladen?":
        "murekapp needs “Chrome for Testing” once (about 185 MB). Download "
        "it now?",
    "Browser herunterladen": "Download browser",
    "Chrome for Testing wird geladen …": "Downloading Chrome for Testing …",
    "Download fehlgeschlagen": "Download failed",
    "Verbinde mit Mureka …": "Connecting to Mureka …",
    "Keine Verbindung.": "Not connected.",
    "Anmeldung nötig.": "Login required.",
    "Nicht angemeldet. Datei → Neu anmelden.":
        "Not logged in. Use File → Log in again.",
    "Browser-Verbindung getrennt – verbinde neu …":
        "Browser connection lost – reconnecting …",
    "Browser-Verbindung wiederhergestellt.": "Browser connection restored.",
    "Neustart des Browsers fehlgeschlagen. murekapp versucht es beim "
    "nächsten Aufruf erneut (F5).":
        "Restarting the browser failed. murekapp will try again with the "
        "next request (F5).",
    "Verbunden.": "Connected.",
    "%d Songs geladen, weitere mit „Weitere Songs laden“.":
        "%d songs loaded, get more with “Load more songs”.",
    "%d Songs.": "%d songs.",
    "Lade Bibliothek …": "Loading library …",
    "%d Song(s) werden erzeugt …": "Generating %d song(s) …",
    "Warte auf den neuen Song …": "Waiting for the new song …",
    "Fertig! Neue Songs stehen in der Bibliothek.":
        "Done! New songs are in the library.",
    "Der neue Song ist noch nicht in der Liste. F5 lädt die Bibliothek "
    "neu.":
        "The new song is not in the list yet. F5 reloads the library.",
    "Keine weiteren Songs.": "No more songs.",
    "Lade weitere Songs …": "Loading more songs …",
    "%d weitere Songs. %s": "%d more songs. %s",
    "Ordner für heruntergeladene Songs": "Folder for downloaded songs",
    "„Speichern unter“ beginnt jetzt im Ordner %s.":
        "“Save as” now starts in the folder %s.",
    "Beende Chrome …": "Closing Chrome …",
}
