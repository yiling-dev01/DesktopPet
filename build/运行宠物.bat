@echo off
chcp 65001 >nul
cd /d "%~dp0.."
rem 用 pythonw 启动，避免出现控制台黑框
if exist "%CD%\.venv\Scripts\pythonw.exe" (
  start "" "%CD%\.venv\Scripts\pythonw.exe" main.py
) else (
  where pythonw >nul 2>nul
  if not errorlevel 1 ( start "" pythonw main.py ) else ( start "" python main.py )
)
