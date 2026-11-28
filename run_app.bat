@echo off
REM Runs the You-Download desktop app from source (no build needed).
cd /d "%~dp0"
if not exist ".venv-build\Scripts\pythonw.exe" (
    echo First run: setting up the app environment...
    py -3 -m venv .venv-build 2>nul || python -m venv .venv-build
    ".venv-build\Scripts\python.exe" -m pip install --upgrade -r requirements.txt --quiet
)
start "" ".venv-build\Scripts\pythonw.exe" you_download_app.py
