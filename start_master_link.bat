@echo off
title Voting Management System - Master Public Link
cd /d "%~dp0"
.\.venv\Scripts\python.exe share_link.py
if errorlevel 1 (
    python share_link.py
)
pause
