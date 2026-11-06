@echo off
rem compile.cmd - murekapp fuer Windows bauen (PyInstaller, --onedir).
rem   compile.cmd        dist\murekapp\murekapp.exe + Selbsttest
rem   compile.cmd zip    zusaetzlich murekapp-<version>-win64.zip
rem Chrome for Testing wird nicht mitgepackt; die App laedt ihn beim
rem ersten Start nach %%USERPROFILE%%\.murekapp\browser.
setlocal
cd /d "%~dp0"
if "%PYTHON%"=="" set PYTHON=python
for /f "tokens=3 delims= " %%v in ('findstr /b "__version__" murekapp\__init__.py') do set VERSION=%%~v
echo == murekapp %VERSION% fuer Windows ==
%PYTHON% -m pip install --quiet -r requirements.txt pyinstaller || exit /b 1
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
%PYTHON% -m PyInstaller --noconfirm --log-level WARN murekapp.spec || exit /b 1
echo == Selbsttest des Pakets ==
rem console=False: kein stdout, daher Ergebnis ueber eine Datei
set MUREKAPP_SELFTEST_LOG=%CD%\selftest.log
dist\murekapp\murekapp.exe --selftest
set RC=%ERRORLEVEL%
type selftest.log
del selftest.log
set MUREKAPP_SELFTEST_LOG=
if not "%RC%"=="0" (echo FEHLER: Selbsttest fehlgeschlagen & exit /b 1)
if /i "%1"=="zip" (
  if exist murekapp-%VERSION%-win64.zip del murekapp-%VERSION%-win64.zip
  rem tar statt Compress-Archive: das schreibt Pfade mit Backslash
  tar -a -c -f murekapp-%VERSION%-win64.zip -C dist murekapp || exit /b 1
  echo Fertig: murekapp-%VERSION%-win64.zip
) else (
  echo Fertig: dist\murekapp\murekapp.exe
)
