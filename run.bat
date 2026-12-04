@echo off
echo ========================================================
echo       Voting Management System - Local Web Server
echo ========================================================
echo Starting system at http://127.0.0.1:5000 ...
echo Press Ctrl+C in this window to stop the server.
echo ========================================================
if exist ".\.venv\Scripts\python.exe" (
    .\.venv\Scripts\python.exe main.py
) else (
    python main.py
)
pause

