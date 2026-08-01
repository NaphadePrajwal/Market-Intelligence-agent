@echo off
REM Start the InsightForge backend with UTF-8 encoding forced at process level.
REM This prevents 'charmap' codec crashes when LLM tool results contain emoji.
SET PYTHONIOENCODING=utf-8
SET PYTHONUTF8=1
chcp 65001 >nul 2>&1
cd /d "%~dp0"
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8002 --timeout-keep-alive 300
