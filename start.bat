@echo off
cd /d "%~dp0"

set PY=python
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 goto nopython
  set PY=py
)

%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 goto nopython

%PY% -c "import winotify" >nul 2>nul
if errorlevel 1 (
  echo Installing the notification library, please wait...
  %PY% -m pip install --quiet winotify
  if errorlevel 1 goto pipfail
)

if "%PY%"=="py" (start "" pyw main.py) else (start "" pythonw main.py)
exit /b 0

:nopython
echo.
echo Python was not found or does not work properly.
echo Install Python 3.9 or newer from https://www.python.org/downloads/
echo and make sure to tick "Add python.exe to PATH" on the first screen.
echo Then run this file again.
echo.
pause
exit /b 1

:pipfail
echo.
echo Could not install the notification library. Check your internet connection
echo and run this file again.
echo.
pause
exit /b 1
