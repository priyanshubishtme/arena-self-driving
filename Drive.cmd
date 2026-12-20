@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe scripts\play_human.py
if errorlevel 1 pause
