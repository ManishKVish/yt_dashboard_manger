@echo off
title AI Shorts Studio - Web Dashboard & Multi-Channel Autopilot
color 0B
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"

echo ======================================================================
echo          AI SHORTS STUDIO - MULTI-CHANNEL WEB DASHBOARD
echo ======================================================================
echo.
echo Starting Studio Server on http://localhost:5050 ...
echo Opening Web Dashboard in your browser...
echo.

:: Open browser after 2 seconds
start "" "http://localhost:5050"

:: Launch python flask web server
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" channel_hub_web.py

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Web Server stopped or exited with an error.
    pause
)
