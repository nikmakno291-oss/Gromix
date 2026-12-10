@echo off
setlocal
title Gromix - Load dictionaries
cd /d "%~dp0"
echo ========================================
echo        GROMIX DICTIONARY LOADER
echo ========================================
echo.
if not exist "LOAD_WORDS.ps1" (
  echo ERROR: LOAD_WORDS.ps1 was not found.
  pause
  exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CD%\LOAD_WORDS.ps1"
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
  echo Dictionary loading failed. Read the message above.
) else (
  echo Dictionaries loaded successfully.
)
echo.
pause
exit /b %RESULT%
