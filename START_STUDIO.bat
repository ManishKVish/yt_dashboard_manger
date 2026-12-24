@echo off
title AI Shorts Auto-Studio Control Center
color 0A
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
echo ======================================================================
echo           Starting AI Shorts Auto-Studio Control Center...
echo ======================================================================
echo.
"C:\Users\cloudbase-admin\AppData\Local\Programs\Python\Python311\python.exe" studio_hub.py
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] The studio encountered an issue or exited with an error code.
    echo.
    pause
)
