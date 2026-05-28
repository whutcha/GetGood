@echo off
REM ===== Build a standalone Windows .exe (optional) =====
REM After this, dist\GetBetter.exe runs with NO Python needed.
cd /d "%~dp0"
py -m pip install pyinstaller
py -m PyInstaller --onefile --windowed --name GetBetter ^
  --collect-all lupa --collect-all matplotlib --collect-all anthropic app.py
echo.
echo If it succeeded, your app is at:  dist\GetBetter.exe
pause
