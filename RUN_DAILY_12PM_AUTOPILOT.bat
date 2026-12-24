@echo off
title Tiny Tunes World - Daily 12 PM Auto-Publisher (2 Videos/Day)
color 0B
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
echo ======================================================================
echo    Starting Tiny Tunes World Daily 12 PM Auto-Publisher
echo    Posts 2 Videos Daily across YouTube, Facebook, Instagram & Telegram
echo ======================================================================
echo.
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" daily_scheduler.py
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Scheduler encountered an issue.
    pause
)
