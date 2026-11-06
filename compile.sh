#!/bin/sh
# compile.sh — murekapp fuer macOS bauen und paketieren (Vorbild: klango4).
#
#   ./compile.sh            murekapp.app bauen (PyInstaller) + Selbsttest
#   ./compile.sh --dmg      zusaetzlich murekapp-<version>-mac.dmg erzeugen
#   ./compile.sh --release  mit Developer ID signieren, bei Apple
#                           notarisieren und eine notarisierte .dmg erzeugen
#
# --release liest die Zugangsdaten aus compile.sh.dat in diesem Ordner,
# sonst aus ../klango/compile.sh.dat (dieselbe Developer ID; Vorlage:
# ../klango/compile.sh.dat.example). Ohne sie bricht --release ab, statt
# still ein unsigniertes Paket auszuliefern.
set -e

ROOT=$(cd "$(dirname "$0")" && pwd)
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/murekapp/__init__.py" | head -1)
[ -n "$VERSION" ] || VERSION="dev"
PY=${PYTHON:-python3}

DMG=0
RELEASE=0
for a in "$@"; do
	case "$a" in
		--dmg) DMG=1 ;;
		--release) RELEASE=1; DMG=1 ;;
		*) echo "Unbekanntes Argument: $a"; exit 1 ;;
	esac
done

# ---------------------------------------------------------------- Zugangsdaten

ENTITLEMENTS="$ROOT/packaging/macos/entitlements.plist"
if [ "$RELEASE" = 1 ]; then
	DAT="$ROOT/compile.sh.dat"
	[ -f "$DAT" ] || DAT="$ROOT/../klango/compile.sh.dat"
	if [ ! -f "$DAT" ]; then
		echo "FEHLER: compile.sh.dat fehlt (weder hier noch in ../klango)."
		exit 1
	fi
	DATDIR=$(cd "$(dirname "$DAT")" && pwd)
	# shellcheck disable=SC1090
	. "$DAT"
	for v in SIGN_IDENTITY API_KEY_P8 API_KEY_ID API_ISSUER_ID; do
		eval "wert=\$$v"
		[ -n "$wert" ] || { echo "FEHLER: $v fehlt in $DAT"; exit 1; }
	done
	case "$API_KEY_P8" in
		/*) ;;
		*) API_KEY_P8="$DATDIR/$API_KEY_P8" ;;
	esac
	[ -f "$API_KEY_P8" ] || { echo "FEHLER: API-Schluessel nicht gefunden: $API_KEY_P8"; exit 1; }
	security find-identity -v -p codesigning | grep -q "$SIGN_IDENTITY" || {
		echo "FEHLER: Signatur-Identitaet nicht im Schluesselbund: $SIGN_IDENTITY"
		exit 1
	}
	echo "Signatur-Identitaet: $SIGN_IDENTITY"
fi

echo "== murekapp $VERSION fuer macOS =="

# ------------------------------------------------------------------ Bauen

cd "$ROOT"
"$PY" -m PyInstaller --version >/dev/null 2>&1 || {
	echo "FEHLER: PyInstaller fehlt ($PY -m pip install pyinstaller)"
	exit 1
}
rm -rf "$ROOT/build" "$ROOT/dist"
"$PY" -m PyInstaller --noconfirm --log-level WARN murekapp.spec

APP="$ROOT/dist/murekapp.app"
[ -d "$APP" ] || { echo "murekapp.app wurde nicht erzeugt"; exit 1; }

# ------------------------------------------------------------ Selbsttest
# Prueft das GEBAUTE Paket (murekapp/__main__.py: selftest): alle Module
# und Abhaengigkeiten vorhanden. Kein Fenster, kein Netz, kein Ton.
# Schlaegt er fehl, wird nichts signiert.

echo "== Selbsttest des Pakets =="
"$APP/Contents/MacOS/murekapp" --selftest || {
	echo "FEHLER: Selbsttest des gebauten Pakets fehlgeschlagen"
	exit 1
}

# ------------------------------------------------- Signieren + Notarisieren

notarisiere() {
	xcrun notarytool submit "$1" \
		--key "$API_KEY_P8" \
		--key-id "$API_KEY_ID" \
		--issuer "$API_ISSUER_ID" \
		--wait
}

if [ "$RELEASE" = 1 ]; then
	echo "== Signieren =="
	# Von innen nach aussen: erst alle Mach-O-Dateien im Bundle, zuletzt
	# das Bundle selbst.
	LISTE=$(mktemp)
	find "$APP/Contents" -type f \
		\( -name '*.dylib' -o -name '*.so' -o -perm +111 \) -print > "$LISTE"
	while IFS= read -r f; do
		case "$(file -b "$f")" in
			*Mach-O*)
				codesign --force --options runtime --timestamp \
					--entitlements "$ENTITLEMENTS" \
					--sign "$SIGN_IDENTITY" "$f"
				;;
		esac
	done < "$LISTE"
	rm -f "$LISTE"

	codesign --force --options runtime --timestamp \
		--entitlements "$ENTITLEMENTS" \
		--sign "$SIGN_IDENTITY" "$APP"
	codesign --verify --strict --verbose=2 "$APP"
	echo "Developer-ID-signiert (Hardened Runtime)."

	echo "== Selbsttest nach dem Signieren =="
	"$APP/Contents/MacOS/murekapp" --selftest

	echo "== App notarisieren (dauert einige Minuten) =="
	APPZIP="$ROOT/murekapp-$VERSION-app.zip"
	rm -f "$APPZIP"
	ditto -c -k --keepParent "$APP" "$APPZIP"
	notarisiere "$APPZIP"
	xcrun stapler staple "$APP"
	xcrun stapler validate "$APP"
	rm -f "$APPZIP"
	echo "App notarisiert und geheftet."
fi

# ------------------------------------------------------------------ DMG

if [ "$DMG" = 1 ]; then
	DMGFILE="$ROOT/murekapp-$VERSION-mac.dmg"
	rm -f "$DMGFILE"
	echo "== DMG erzeugen =="
	STAGE=$(mktemp -d)
	cp -R "$APP" "$STAGE/"
	ln -s /Applications "$STAGE/Applications" 2>/dev/null || true
	hdiutil create -volname "murekapp $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMGFILE"
	rm -rf "$STAGE"

	if [ "$RELEASE" = 1 ]; then
		echo "== DMG signieren und notarisieren =="
		codesign --force --timestamp --sign "$SIGN_IDENTITY" "$DMGFILE"
		notarisiere "$DMGFILE"
		xcrun stapler staple "$DMGFILE"
		xcrun stapler validate "$DMGFILE"
		spctl -a -vvv -t install "$DMGFILE" || true
	fi
	echo "Fertig: $DMGFILE"
else
	echo "Fertig: $APP  (--dmg fuer ein Disk-Image, --release fuer signiert+notarisiert)"
fi
