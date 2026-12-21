@echo off
setlocal
cd /d "%~dp0"
python scripts\run_weather_precip_flex.py --stage forecast --horizon-days 7 %*
if errorlevel 1 exit /b 1
