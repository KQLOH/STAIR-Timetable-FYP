@echo off
setlocal
cd /d "%~dp0.."
if /I "%~1"=="registered-accept" goto policy_ok
if /I "%~1"=="human-confirmed" goto policy_ok
echo Unknown STAIR calendar policy. No application was started.
exit /b 1

:policy_ok
set "STAIR_APP_PYTHON="
call :try_python "%CD%\.venv\Scripts\python.exe"
call :try_python "%CD%\venv\Scripts\python.exe"
call :try_python "%CD%\..\STAIR-Timetable\.venv\Scripts\python.exe"
if not defined STAIR_APP_PYTHON (
  for /f "delims=" %%P in ('where python.exe 2^>nul') do call :try_python "%%P"
)
if not defined STAIR_APP_PYTHON (
  for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do call :try_python "%%~fD\python.exe"
)
if not defined STAIR_APP_PYTHON (
  echo No usable existing Python environment was found for STAIR.
  echo Follow the installation steps in README.md. No packages or user data were changed.
  exit /b 1
)
echo Using Python: %STAIR_APP_PYTHON%
"%STAIR_APP_PYTHON%" -B tools\run_student_app.py --calendar-policy %~1 --open-browser
exit /b %errorlevel%

:try_python
if defined STAIR_APP_PYTHON exit /b 0
if not exist "%~1" exit /b 0
rem Do not invoke Microsoft Store aliases while looking for an interpreter.
if /I "%~dp1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" exit /b 0
"%~1" -B tools\check_student_runtime.py >nul 2>&1
if errorlevel 1 exit /b 0
set "STAIR_APP_PYTHON=%~f1"
exit /b 0
