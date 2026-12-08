@echo off
cd /d "%~dp0"
python -m nemic.congestion serve --open
