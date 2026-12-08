@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0INSTALL_LOCAL_AI.ps1"
if errorlevel 1 (
  echo.
  echo Local runtime installation failed. Check the message above.
) else (
  echo.
  echo Runtime installed. Your own Gromix model weights are still required.
)
pause
