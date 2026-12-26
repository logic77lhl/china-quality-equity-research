@echo off
chcp 65001 >nul
setlocal
set "PY=python"
where %PY% >nul 2>nul || set "PY=py -3"
set "SCRIPT=%~dp0..\research-system\scripts\quarterly_update.py"
"%PY%" -u "%SCRIPT%" %*
echo.
pause
