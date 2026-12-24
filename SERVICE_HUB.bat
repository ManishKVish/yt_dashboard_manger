@echo off
rem Persistent hub for Task Scheduler (KidsShorts_Hub).
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
if not exist logs mkdir logs
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" channel_hub_web.py >> logs\hub_service.log 2>&1
