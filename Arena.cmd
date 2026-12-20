@echo off
cd /d "%~dp0"
set HOST=127.0.0.1
set PORT=8765
echo ARENA   /   Open http://127.0.0.1:8765 after startup
.venv\Scripts\python.exe -m backend.main
pause
