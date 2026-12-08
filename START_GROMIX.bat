@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if exist "%~dp0GROMIX_APP.pyw" (
  where pythonw.exe >nul 2>nul
  if not errorlevel 1 (
    start "" pythonw.exe "%~dp0GROMIX_APP.pyw"
    exit /b 0
  )
)
where python.exe >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10 or newer and enable the PATH option.
  pause
  exit /b 1
)
python "%~dp0GROMIX_APP.pyw"
if errorlevel 1 pause
