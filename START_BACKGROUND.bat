@echo off
title AI Shorts Studio - Background Launcher
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"

echo ======================================================================
echo   Starting the studio server in its OWN minimized window (background)
echo   Dashboard: http://localhost:5050
echo   Close that minimized window to stop the server.
echo ======================================================================

start "AI Shorts Studio :5050" /min "C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" channel_hub_web.py

timeout /t 3 >nul
start "" "http://localhost:5050"
