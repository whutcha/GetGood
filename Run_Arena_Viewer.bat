@echo off
REM ===== Launch the Arena Analytics Viewer (no console window) =====
cd /d "%~dp0"

REM Find pythonw.exe sitting next to whatever python the system uses.
set "PYW="
for /f "delims=" %%P in ('python -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))" 2^>nul') do set "PYW=%%P"

if defined PYW if exist "%PYW%" (
    start "" "%PYW%" arena_app.py
    goto :eof
)

REM Fallback 1: the py launcher's windowless mode
where pyw >nul 2>nul && ( start "" pyw arena_app.py & goto :eof )

REM Fallback 2: plain python (a console window will briefly show)
start "" python arena_app.py
