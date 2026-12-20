@echo off
title Nova - Personal AI Agent
echo Starting Nova Personal AI Agent on http://127.0.0.1:8000 ...
start "" http://127.0.0.1:8000
.\venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload
pause
