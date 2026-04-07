@echo off
title Agentic RAG - Software Methodology Assistant

echo ============================================================
echo  Agentic RAG - Software Methodology Assistant
echo  Powered by AutoGen + Claude Haiku + ChromaDB
echo ============================================================
echo.

:: Check for Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.10+ and add it to PATH.
    pause
    exit /b 1
)

:: Check for .env file
if not exist ".env" (
    echo ERROR: .env file not found.
    echo Please copy .env.example to .env and add your ANTHROPIC_API_KEY.
    echo.
    pause
    exit /b 1
)

:: Install dependencies if needed
echo Checking dependencies...
python -c "import autogen" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install dependencies.
        pause
        exit /b 1
    )
    echo.
)

:: Launch Streamlit app
echo Starting Streamlit app...
echo The app will open in your browser automatically.
echo Press Ctrl+C in this window to stop the server.
echo.
streamlit run app.py

pause
