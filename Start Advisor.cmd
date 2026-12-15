@echo off
setlocal
cd /d "%~dp0"
set "ADVISOR_PYTHON=%~dp0..\..\.venv\Scripts\python.exe"
if not exist "%ADVISOR_PYTHON%" (
  echo Advisor's Python environment could not be found.
  pause
  exit /b 1
)
"%ADVISOR_PYTHON%" "%~dp0scripts\start_local_advisor.py"
if errorlevel 1 pause
