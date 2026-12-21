@echo off
setlocal
cd /d "%~dp0"
python scripts\run_weather_precip_flex.py --stage refresh %*
if errorlevel 1 exit /b 1
python scripts\run_weather_precip_flex.py --stage train_bundle
if errorlevel 1 exit /b 1
echo Verified bundle at "%CD%\models\weather_precip_flex\latest\bundle_manifest.json"
