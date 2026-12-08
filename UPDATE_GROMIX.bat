@echo off
setlocal
title Gromix Update
cd /d "%~dp0"
echo ========================================
echo              GROMIX UPDATE
echo ========================================
echo.
if not exist "UPDATE_GROMIX.ps1" (
    echo ERROR: UPDATE_GROMIX.ps1 was not found.
    echo Put both update files in the same folder.
    pause
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CD%\UPDATE_GROMIX.ps1"
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
    echo Update failed. Read the error message above.
) else (
    echo Update completed successfully.
)
echo.
pause
exit /b %RESULT%
