@echo off
cd /d "%~dp0.."

set PY=python
where python >nul 2>nul
if errorlevel 1 set PY=py

echo === Installing tools ===
%PY% -m pip install --upgrade pyinstaller winotify
if errorlevel 1 goto fail

echo === Building the app (this takes a few minutes) ===
%PY% -m PyInstaller --noconfirm --clean --noconsole --onedir --name VocabTrainer --icon assets/vocab.ico --add-data "assets;assets" --add-data "web;web" --collect-all winotify main.py
if errorlevel 1 goto fail

copy /Y README.md dist\VocabTrainer\README.md >nul
powershell -NoProfile -Command "Compress-Archive -Path 'dist\VocabTrainer' -DestinationPath 'VocabTrainer.zip' -Force"

echo.
echo Done! The file to share with others is: VocabTrainer.zip
pause
exit /b 0

:fail
echo.
echo Build failed. Please check the messages above.
pause
exit /b 1
