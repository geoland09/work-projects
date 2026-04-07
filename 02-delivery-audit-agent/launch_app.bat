@echo off
title Delivery Audit Agent
cd /d "%~dp0"
echo.
echo  Starting Delivery Audit Agent...
echo  Your browser will open at http://localhost:8501
echo.
echo  Press Ctrl+C in this window to stop the app.
echo.
streamlit run app.py
pause
