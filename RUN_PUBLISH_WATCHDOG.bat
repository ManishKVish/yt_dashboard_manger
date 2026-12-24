@echo off
REM Publishing watchdog: promote due retries, park stuck jobs, expire old ones.
REM It never uploads. The autopilot still makes the only upload call.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONPATH=%~dp0
python -m reliability watchdog --apply --notify
