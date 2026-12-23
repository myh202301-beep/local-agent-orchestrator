@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw -X utf8 -B "%~dp0app.py") || (python -X utf8 -B "%~dp0app.py")
