@echo off
REM Daily credential and permission health. Read only, except the health rows
REM it writes to state\reliability.db. It never uploads.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONPATH=%~dp0
python -m reliability health
python -m reliability check --save
python -m reliability summary
pause
