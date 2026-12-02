@echo off
setlocal
cd /d "%~dp0"
echo STAIR human-confirmed mode: personal local test calendar.
echo Check your timetable, preview changes, then explicitly approve and apply.
echo Personal confirmation is not registered research ACCEPT.
call "%~dp0tools\start_student_app.cmd" human-confirmed
if errorlevel 1 (
  echo STAIR did not start. Read the startup message above. Existing servers were not stopped.
  pause
)
