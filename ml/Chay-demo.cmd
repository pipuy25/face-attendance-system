@echo off
cd /d "%~dp0.."
where py >nul 2>&1
if errorlevel 1 (
  python ml\start.py
) else (
  py -3 ml\start.py
)
if errorlevel 1 pause
