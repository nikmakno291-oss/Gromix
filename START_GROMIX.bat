@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Запуск Gromix...
python -m gromix.server
pause
