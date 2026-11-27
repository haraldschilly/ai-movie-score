@echo off
rem Klangbruecke-Studio starten: Doppelklick. Beenden: dieses Fenster schliessen.
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
uv run studio
if errorlevel 1 pause
