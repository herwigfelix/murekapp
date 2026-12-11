# murekapp.spec — PyInstaller-Bauplan für murekapp.app (macOS) bzw.
# dist/murekapp/ (Windows/Linux). Aufruf über ./compile.sh bzw.
# compile.cmd (Windows).
#
# Chrome for Testing wird NICHT mitgepackt: die App lädt ihn beim ersten
# Start nach ~/.murekapp/browser (wie klango4).

import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH)
VERSION = re.search(r'__version__ = "(.*?)"',
                    (ROOT / "murekapp" / "__init__.py").read_text()).group(1)

a = Analysis(
    [str(ROOT / "murekapp_launcher.py")],
    pathex=[str(ROOT)],
    hiddenimports=collect_submodules("murekapp") + collect_submodules("mutagen"),
    # wx-eigene Texte (Ja/Nein, Abbrechen, Systemmenü) auf Deutsch; Englisch
    # ist in wx eingebaut
    datas=collect_data_files("wx", includes=["locale/de/LC_MESSAGES/*.mo"]),
    excludes=["tkinter", "matplotlib", "numpy", "PIL", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="murekapp",
    console=False,
    argv_emulation=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="murekapp")
if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="murekapp.app",
        bundle_identifier="app.murekapp",
        version=VERSION,
        info_plist={
            "CFBundleName": "murekapp",
            "CFBundleDisplayName": "murekapp",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            # Systemdialoge (Sichern unter, Öffnen) in der Sprache der App;
            # murekapp setzt AppleLanguages für app.murekapp (i18n.py)
            "CFBundleDevelopmentRegion": "en",
            "CFBundleLocalizations": ["de", "en"],
            "LSMinimumSystemVersion": "11.0",
        },
    )
