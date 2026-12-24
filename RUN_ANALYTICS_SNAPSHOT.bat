@echo off
title Growth OS - Numbers Snapshot
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set PYTHONIOENCODING=utf-8
echo Reading fresh numbers, then taking one reading per post...
python -m growth_os.analytics --snapshot
echo.
python -m growth_os.performance
pause
