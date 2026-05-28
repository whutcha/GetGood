@echo off
REM ===== Build a standalone Windows .exe (optional) =====
REM After this, dist\arena_app.exe runs with NO Python needed.
cd /d "%~dp0"
py -m pip install pyinstaller
py -m PyInstaller --onefile --windowed --name ArenaAnalyticsViewer ^
  --collect-all lupa arena_app.py
echo.
echo If it succeeded, your app is at:  dist\ArenaAnalyticsViewer.exe
pause
