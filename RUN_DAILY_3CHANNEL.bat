@echo off
title 3-Channel Daily Autopilot
cd /d "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
echo.
echo ============================================================
echo   SLOT AUTOPILOT
echo   tinytunes / sharper_daily / gta6_central / mansi_wanders
echo   09:00  sharper_daily + tinytunes
echo   14:00  sharper_daily + mansi_wanders
echo   20:00  gta6_central
echo   Total: 5 uploads a day
echo ============================================================
echo.
python three_channel_autopilot.py
pause
