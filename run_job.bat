@echo off
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set "PATH=C:\Users\cloudbase-admin\AppData\Local\Microsoft\WinGet\Links;%PATH%"
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" auto_runner.py >> automator.log 2>&1
