@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
echo Starting Gromix...
python -m gromix.server
if errorlevel 1 (
  echo.
  echo Gromix could not start. Check that Python is installed and available as python.
)
pause
