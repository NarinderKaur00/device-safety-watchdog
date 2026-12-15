@echo off
REM ============================================================
REM  Device Safety Watchdog - one-click launcher (Windows)
REM  Starts the API (backend) + the React UI, then opens it.
REM ============================================================
cd /d "%~dp0"
title Device Safety Watchdog

echo Starting the backend API and the React UI...

REM 1) Backend API (FastAPI) on port 8000
start "Watchdog API" cmd /k python -m uvicorn api:app --port 8000

REM 2) Frontend (React / Vite) on port 5173
start "Watchdog UI" cmd /k "cd frontend && npm run dev"

REM Give them a moment, then open the app
timeout /t 9 /nobreak >nul
start "" http://localhost:5173

echo.
echo App opening at http://localhost:5173
echo (Two terminal windows were opened: the API and the UI. Close them to stop.)
