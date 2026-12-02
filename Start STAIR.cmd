@echo off
setlocal
cd /d "%~dp0"
call "%~dp0tools\start_student_app.cmd" registered-accept
if errorlevel 1 (
  echo STAIR did not start. Read the startup message above. Existing servers were not stopped.
  pause
)
