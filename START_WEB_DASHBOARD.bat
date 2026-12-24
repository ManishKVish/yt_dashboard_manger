@echo off
title Tiny Tunes World - Web Control Studio
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set "PATH=C:\Users\cloudbase-admin\AppData\Local\Microsoft\WinGet\Links;%PATH%"

echo ============================================================
echo   TINY TUNES WORLD — AUTONOMOUS WEB STUDIO & SCHEDULER
echo ============================================================
echo Starting server on http://localhost:5050 ...
echo.
echo Dashboard URL: http://localhost:5050
echo (Opening in your browser now...)
echo.

start "" "http://localhost:5050"
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" web_server.py
pause
