@echo off
title Delivery Audit Agent - Setup
cd /d "%~dp0"
echo.
echo  ============================================
echo   Delivery Audit Agent - First-time Setup
echo  ============================================
echo.
echo  Step 1/2: Installing Python dependencies...
echo.
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: pip install failed. Make sure Python is installed and in your PATH.
    pause
    exit /b 1
)
echo.
echo  Step 2/2: Starting Delivery Audit Agent...
echo  Your browser will open at http://localhost:8501
echo.
echo  Press Ctrl+C in this window to stop the app.
echo.
streamlit run app.py
pause
