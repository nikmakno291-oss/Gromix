@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
title Gromix Console
where python.exe >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer was not found.
  pause
  exit /b 1
)
python -m gromix.console
if errorlevel 1 (
  echo.
  echo Gromix console closed with an error.
  pause
)
