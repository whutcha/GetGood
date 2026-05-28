@echo off
REM ===== Arena Analytics Viewer - one-time setup =====
REM Installs the Python packages the app needs. Run this once.

echo Installing required packages (lupa, pandas, openpyxl)...
py -m pip install --upgrade pip
py -m pip install lupa pandas openpyxl

echo.
echo Done. You can now double-click  Run_Arena_Viewer.bat  to launch the app.
pause
