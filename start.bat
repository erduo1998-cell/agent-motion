@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -B install.py --from-dir downloads %*
) else (
  py -3 -B install.py --from-dir downloads %*
)
set "AGENT_MOTION_EXIT=%ERRORLEVEL%"
pause
exit /b %AGENT_MOTION_EXIT%
