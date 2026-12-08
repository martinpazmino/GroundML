@echo off
REM GroundML starten (Windows): Doppelklick oder "start.bat" in der Eingabeaufforderung.
REM Seite im Stil von Orange: http://localhost:8700 - der Browser oeffnet sich selbst.
REM Beim ersten Start wird .venv angelegt und alles installiert (Orange Data Mining, einige Minuten).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Erste Einrichtung: virtuelle Umgebung .venv ...
  py -3.13 -m venv .venv 2>nul || py -3 -m venv .venv 2>nul || python -m venv .venv
  if not exist ".venv\Scripts\python.exe" (
    echo Python 3.11 oder neuer wird gebraucht, am besten 3.13: https://www.python.org/downloads/
    pause
    exit /b 1
  )
  ".venv\Scripts\python" -m pip install --upgrade pip
  REM exakte Versionen (constraints.txt gilt fuer Python 3.13); mit einer anderen Version ohne sie
  ".venv\Scripts\python" -m pip install -r requirements.txt -c constraints.txt || ".venv\Scripts\python" -m pip install -r requirements.txt || (pause & exit /b 1)
  REM meldet das Add-on in Orange an (Kategorie GroundML im Canvas: .venv\Scripts\python -m Orange.canvas)
  ".venv\Scripts\python" -m pip install -e . --no-deps
)
REM fehlende Pakete einer neueren Version nachinstallieren (z. B. fastapi nach einem Update)
".venv\Scripts\python" -c "import Orange, fastapi, uvicorn, multipart" 2>nul || ".venv\Scripts\python" -m pip install -r requirements.txt
".venv\Scripts\python" -m groundml server --port 8700
pause
