@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0INSTALL_LOCAL_AI.ps1"
if errorlevel 1 (
  echo.
  echo Local AI installation failed. Check the message above.
) else (
  echo.
  echo Installation completed. Start Gromix.
)
pause
