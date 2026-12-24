@echo off
title Stop Tiny Tunes World Automator
echo Stopping any running automator background processes...
taskkill /f /im pythonw.exe >nul 2>&1
echo [OK] Background daemon stopped.
pause
