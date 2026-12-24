@echo off
rem Daily analytics snapshot + performance matrix.
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
if not exist logs mkdir logs
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" -m growth_os.analytics --snapshot >> logs\analytics_service.log 2>&1
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" -m growth_os.performance >> logs\analytics_service.log 2>&1
