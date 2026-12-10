@echo off
REM Start SolarHome Forecast without VS Code: double-click this file.
REM The app opens in your browser (http://localhost:8501). Close this window to stop it.
title SolarHome Forecast
cd /d "%~dp0"
set PY=%USERPROFILE%\anaconda3\python.exe
if not exist "%PY%" set PY=python
"%PY%" -m streamlit run app\app.py
pause
