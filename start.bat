@echo off
cd /d "%~dp0"

set PY=python
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 goto nopython
  set PY=py
)

%PY% --version >nul 2>nul
if errorlevel 1 goto nopython

if "%PY%"=="py" (start "" pyw main.py) else (start "" pythonw main.py)
exit /b 0

:nopython
if exist "dist\VocabTrainer\VocabTrainer.exe" (
  if not defined VOCAB_DATA_DIR set "VOCAB_DATA_DIR=%CD%"
  start "" "dist\VocabTrainer\VocabTrainer.exe"
  exit /b 0
)
echo.
echo Python was not found or does not work properly.
echo Install Python 3.9 or newer from https://www.python.org/downloads/
echo and make sure to tick "Add python.exe to PATH" on the first screen.
echo Then run this file again.
echo.
pause
exit /b 1
