@echo off
setlocal
title Gromix - update
cd /d "%~dp0"
chcp 65001 >nul
echo ========================================
echo              GROMIX UPDATE
echo ========================================
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0UPDATE_GROMIX.ps1"
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
  echo Обновление завершилось с ошибкой. Смотри сообщение выше.
) else (
  echo Проверка завершена.
)
echo.
pause
exit /b %RESULT%
