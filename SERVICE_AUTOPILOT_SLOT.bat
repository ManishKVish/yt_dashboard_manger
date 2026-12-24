@echo off
rem Runs the current autopilot slot (14:00, 17:00 or 20:00 local, all after the 13:30 IST quota reset).
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
if not exist logs mkdir logs
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" three_channel_autopilot.py --now >> logs\autopilot_service.log 2>&1
