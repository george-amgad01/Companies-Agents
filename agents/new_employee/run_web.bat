@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo.
echo   Onboarding Buddy - Web UI
echo   http://127.0.0.1:8000
echo.

REM Prefer the project venv; fall back to a common local venv; then system python.
set "PY_EXE=python"
if exist ".venv\Scripts\python.exe" set "PY_EXE=.venv\Scripts\python.exe"
if exist "D:\freelancing_platform\.venv\Scripts\python.exe" set "PY_EXE=D:\freelancing_platform\.venv\Scripts\python.exe"

REM The backend auto-loads key.txt and the same LLM defaults as run.bat,
REM so the chat has the same agent capabilities (Arabic + general answers).
"%PY_EXE%" -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
echo.
pause
