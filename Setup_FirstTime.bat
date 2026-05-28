@echo off
REM ===== GetGood - one-time setup =====
REM Installs the Python packages the app needs. Run this once.

echo Installing required packages...
py -m pip install --upgrade pip
py -m pip install lupa pandas openpyxl matplotlib anthropic

echo.
echo Done. You can now double-click  Run_GetGood.bat  to launch the app.
pause
