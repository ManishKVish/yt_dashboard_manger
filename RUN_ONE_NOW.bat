@echo off
title Tiny Tunes World - Run 1 Short Now
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set "PATH=C:\Users\cloudbase-admin\AppData\Local\Microsoft\WinGet\Links;%PATH%"

echo ======================================================
echo    MANUAL TRIGGER: CREATING AND UPLOADING 1 SHORT
echo ======================================================
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" auto_runner.py
echo ======================================================
echo Done! Check YouTube channel @tinytunesworld.
pause
