@echo off
cd /d "%~dp0"
python -m pd_washouts.forward --open
if errorlevel 1 pause
