@echo off
title AI Shorts Studio - Preflight Health Check
color 0E
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set "PATH=C:\Users\cloudbase-admin\AppData\Local\Microsoft\WinGet\Links;%PATH%"
set "PYTHONIOENCODING=utf-8"

echo ======================================================
echo    PREFLIGHT - TOKENS, QUEUES, HUB FRESHNESS
echo ======================================================
echo.
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" preflight.py
echo.
echo Exit code %errorlevel%   (1 = something needs attention)
pause
