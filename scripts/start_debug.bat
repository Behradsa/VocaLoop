@echo off
cd /d "%~dp0.."
set PY=python
where python >nul 2>nul
if errorlevel 1 set PY=py
%PY% --version
%PY% main.py
echo.
echo (If there is an error above, send it to the person who gave you this program.)
pause
