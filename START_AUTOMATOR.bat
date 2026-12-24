@echo off
title Tiny Tunes World - Automator Daemon
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set "PATH=C:\Users\cloudbase-admin\AppData\Local\Microsoft\WinGet\Links;%PATH%"

echo ======================================================
echo    STARTING TINY TUNES WORLD AUTONOMOUS DAEMON
echo ======================================================
echo Schedule: Every 8 hours (3 daily automated Shorts)
echo Running silently in background via pythonw...

start "" "C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\pythonw.exe" daemon.py
echo [OK] Daemon is now running in the background!
echo Check 'automator.log' anytime for live status and video upload links.
pause
