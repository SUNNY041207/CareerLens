@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" scripts\fetch_data.py || goto fail
".venv\Scripts\python.exe" scripts\build_data.py || goto fail
call npm.cmd --prefix web ci || goto fail
call npm.cmd --prefix web run build || goto fail
".venv\Scripts\python.exe" -m unittest discover -v || goto fail
echo Ready. Run start.cmd to open CareerLens.
exit /b 0
:fail
echo Setup failed. Check README.md and the error above.
pause
exit /b 1
